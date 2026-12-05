"""Offline tests of frontier-burst's money, ledger, lifetime and launch logic. No AWS call is made:
a fake stands in for the AWS class, and any call it doesn't expect fails the test.

  python3 -m unittest -v test_burst      (from this directory)
"""
import datetime as dt
import io
import importlib.util
import json
import os
import signal
import subprocess
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('burst', os.path.join(os.path.dirname(__file__), 'burst.py'))
burst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(burst)

CFG = burst.load_config()
UTC = dt.timezone.utc

# The reaper is a real launchd job: a test that reaches launchctl or the real plist path loads or
# removes the user's reaper. Tests that exercise the reaper patch both with fakes of their own.
_real_run = subprocess.run
_GUARDS = [mock.patch.object(burst, 'reaper_paths', side_effect=AssertionError('test reached the real reaper plist')),
           mock.patch.object(burst.subprocess, 'run', lambda cmd, *a, **k: (_ for _ in ()).throw(
               AssertionError(f'test reached the real launchd: {cmd}')) if cmd[:1] == ['launchctl']
               else _real_run(cmd, *a, **k))]


def setUpModule():
    for g in _GUARDS:
        g.start()


def tearDownModule():
    for g in _GUARDS:
        g.stop()
T0 = dt.datetime(2026, 10, 24, 12, 0, tzinfo=UTC)


def at(h, m=0, day=24):
    return dt.datetime(2026, 10, day, h, m, tzinfo=UTC)


def entry(lid='a', start=T0, hours=2.0, price=0.27, allowance=1.0):
    return burst.new_entry(CFG, lid, 'c7g.4xlarge', 'us-west-2d', 0.2164, price, hours, start, allowance)


def rate(price=0.27):
    return price + CFG['ipv4PerHour'] + CFG['volumeGb'] * CFG['ebsGbMonth'] / 730


class Money(unittest.TestCase):
    def test_one_run_length(self):
        e = entry()
        want = rate() * (2 + CFG['marginMinutes'] / 60) + (1.0 + burst.other_egress_gb(CFG)) * CFG['egressPerGb']
        # The cap check charges the new entry at its start; the ledger charges the same entry later.
        self.assertAlmostEqual(burst.charge(CFG, e, T0), want)
        self.assertAlmostEqual(burst.charge(CFG, e, at(13)), want)

    def test_open_past_deadline_keeps_growing(self):
        e = entry()
        self.assertAlmostEqual(burst.charge(CFG, e, at(15)) - burst.charge(CFG, e, at(14)), rate())

    def test_closed_early_charges_actual(self):
        e = dict(entry(), end=burst.ts(at(12, 30)))
        self.assertAlmostEqual(burst.charge(CFG, e, at(20)),
                               rate() * (0.5 + CFG['marginMinutes'] / 60)
                               + (1.0 + burst.other_egress_gb(CFG)) * CFG['egressPerGb'])

    def test_egress_larger_than_allowance(self):
        e = dict(entry(), egressGb=3.0)
        self.assertAlmostEqual(burst.charge(CFG, e, T0) - burst.charge(CFG, entry(), T0), 2 * CFG['egressPerGb'])

    def test_rolling_window(self):
        old = dict(entry('old', start=at(8, day=23)), end=burst.ts(at(10, day=23)))       # ended 26 h ago
        recent = dict(entry('rec', start=at(10, day=23)), end=burst.ts(at(13, day=23)))   # ended 23 h ago
        failed = dict(entry('f'), failed=True)
        open_ = entry('o', start=at(11))
        es = {e['id']: e for e in (old, recent, failed, open_)}
        total = burst.spend(CFG, es, T0)
        self.assertAlmostEqual(total, burst.charge(CFG, recent, T0) + burst.charge(CFG, open_, T0))

    def test_fold(self):
        ev = [dict(entry(), event='intent'), {'event': 'launched', 'id': 'a', 'instance': 'i-1'},
              {'event': 'egress', 'id': 'a', 'gb': 0.5}, {'event': 'job', 'id': 'a', 'exit': 0, 'seconds': 9},
              {'event': 'closed', 'id': 'a', 'end': burst.ts(at(13))}, {'event': 'closed', 'id': 'zz', 'end': 'x'}]
        e = burst.fold(ev)['a']
        self.assertEqual((e['instance'], e['egressGb'], e['jobSeconds'], e['end']), ('i-1', 0.5, 9, burst.ts(at(13))))


class FakeAWS:
    """Answers from tables; records every call; fails on a call it has no answer for."""

    def __init__(self, live=(), states=None, tokens=None, terminate_ok=(True,), run_ok=True, ended=None,
                 run_errors=None, zones=('us-west-2d',), schedule_err=None):
        self.live, self.states, self.tokens = list(live), dict(states or {}), dict(tokens or {})
        self.terminate_ok, self.run_ok, self.ended = list(terminate_ok), run_ok, dict(ended or {})
        self.run_errors, self.zones = dict(run_errors or {}), zones
        self.schedule_err = schedule_err          # create-schedule's error, if it fails
        self.schedules = {}                       # name: the create-schedule arguments, until deleted
        self.created = []                         # every create-schedule's arguments, as sent
        self.calls = []
        self.on_run = None

    def check_account(self):
        pass

    def live_instances(self):
        return self.live

    def find_by_token(self, token):
        return [{'instance': i} for i in self.tokens.get(token, [])]

    def state_by_id(self, iid):
        return self.states.get(iid, 'notfound'), self.ended.get(iid)

    def terminate(self, iids):
        self.calls.append(('terminate', tuple(iids)))
        ok = self.terminate_ok.pop(0) if len(self.terminate_ok) > 1 else self.terminate_ok[0]
        if ok:
            for i in iids:
                self.states[i] = 'shutting-down'
        return ok

    def network(self):
        return {'vpc': 'vpc-b', 'subnets': {z: 'subnet-' + z[-1] for z in ('us-west-2a', 'us-west-2b', 'us-west-2d')},
                'sg': {'GroupId': 'sg-b', 'IpPermissions': []}}

    def spot_prices(self, types):
        base = {'us-west-2d': 0.2164, 'us-west-2a': 0.2789, 'us-west-2b': 0.2838}
        return {(types[0], z): base[z] for z in self.zones}

    def call(self, *args, dry=False):
        self.calls.append(args[:2])
        if args[:2] == ('scheduler', 'create-schedule'):
            if self.schedule_err:
                return burst.Res(False, None, self.schedule_err)
            self.schedules[args[args.index('--name') + 1]] = args
            self.created.append(args)
            return burst.Res(True, {'ScheduleArn': 'arn:aws:scheduler:x'})
        if args[:2] == ('scheduler', 'delete-schedule'):
            self.schedules.pop(args[args.index('--name') + 1], None)
            return burst.Res(True, {})
        if args[:2] == ('ec2', 'run-instances'):
            if self.on_run:
                self.on_run(args)
            subnet = json.loads(args[args.index('--network-interfaces') + 1])[0]['SubnetId'] if '--network-interfaces' in args else ''
            if subnet in self.run_errors:
                return burst.Res(False, None, self.run_errors[subnet])
            if self.run_ok:
                tok = args[args.index('--client-token') + 1]
                self.tokens.setdefault(tok, ['i-new'])
                self.states['i-new'] = 'pending'
                return burst.Res(True, {'Instances': [{'InstanceId': 'i-new'}]})
            return burst.Res(False, None, 'RequestLimitExceeded')
        raise AssertionError(f'unexpected AWS call {args[:2]}')

    def __call__(self, *args):
        self.calls.append(args[:2])
        if args[:2] in (('ec2', 'authorize-security-group-ingress'), ('ec2', 'revoke-security-group-ingress')):
            return {}
        if args[:2] == ('ec2', 'describe-vpcs'):              # no burst-tagged network: setup can go ahead
            return {'Vpcs': []}
        if args[:2] == ('ec2', 'describe-internet-gateways'):
            return {'InternetGateways': []}
        raise AssertionError(f'unexpected AWS call {args[:2]}')


def live(iid, price=0.3, launch=at(11), deadline=at(13)):
    return {'instance': iid, 'type': 'c7g.4xlarge', 'state': 'running', 'ip': None, 'launch': launch,
            'maxPrice': price, 'deadline': deadline, 'volumeGb': 16, 'ledgerId': None}


class Reconcile(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.led = burst.Ledger(self.d.name)

    def tearDown(self):
        self.d.cleanup()

    def put(self, *events):
        with self.led.locked():
            for e in events:
                self.led.append(e)

    def rec(self, aws, t):
        with self.led.locked():
            return burst.reconcile(CFG, aws, self.led, t)

    def test_intent_resolved_by_client_token(self):
        self.put(dict(entry(), event='intent'))
        self.rec(FakeAWS(tokens={'a': ['i-9']}, states={'i-9': 'running'}), at(12, 1))
        self.assertEqual(self.led.entries()['a']['instance'], 'i-9')

    def test_intent_without_instance_counts_until_grace_then_fails(self):
        self.put(dict(entry(), event='intent'))
        self.rec(FakeAWS(), at(12, 5))
        self.assertFalse(self.led.entries()['a'].get('failed'))
        self.assertGreater(burst.spend(CFG, self.led.entries(), at(12, 5)), 0)
        self.rec(FakeAWS(), at(12, 11))
        self.assertTrue(self.led.entries()['a']['failed'])
        self.assertEqual(burst.spend(CFG, self.led.entries(), at(12, 11)), 0)

    def test_tag_describe_missing_a_running_instance_closes_nothing(self):
        self.put(dict(entry(), event='intent'), {'event': 'launched', 'id': 'a', 'instance': 'i-1'})
        self.rec(FakeAWS(live=[], states={'i-1': 'running'}), at(12, 2))
        self.assertIsNone(self.led.entries()['a'].get('end'))

    def test_closed_only_by_describe_by_id(self):
        self.put(dict(entry(), event='intent'), {'event': 'launched', 'id': 'a', 'instance': 'i-1'})
        self.rec(FakeAWS(states={'i-1': 'notfound'}), at(12, 30))        # young NotFound: eventual consistency
        self.assertIsNone(self.led.entries()['a'].get('end'))
        self.rec(FakeAWS(states={'i-1': 'terminated'}), at(12, 40))
        self.assertEqual(self.led.entries()['a']['end'], burst.ts(at(12, 40)))

    def test_old_notfound_closes(self):
        self.put(dict(entry(), event='intent'), {'event': 'launched', 'id': 'a', 'instance': 'i-1'})
        self.rec(FakeAWS(states={'i-1': 'notfound'}), at(14, 30))
        self.assertTrue(self.led.entries()['a'].get('end'))

    def test_untracked_instance_adopted_and_still_counted_after_it_ends(self):
        self.rec(FakeAWS(live=[live('i-x')], states={'i-x': 'running'}), at(12))
        self.assertIn('adopt-i-x', self.led.entries())
        self.rec(FakeAWS(live=[], states={'i-x': 'terminated'}), at(13))
        e = self.led.entries()['adopt-i-x']
        self.assertTrue(e['end'])
        self.assertGreater(burst.spend(CFG, self.led.entries(), at(14)), 0)

    def test_untracked_without_cost_tags_blocks(self):
        p = self.rec(FakeAWS(live=[live('i-y', price=None, deadline=None)]), at(12))
        self.assertEqual(len(p), 1)


class Terminate(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.led = burst.Ledger(self.d.name)
        with self.led.locked():
            self.led.append(dict(entry(), event='intent'))
            self.led.append({'event': 'launched', 'id': 'a', 'instance': 'i-1'})
        self.sleep = mock.patch.object(burst.time, 'sleep', lambda s: None)
        self.sleep.start()

    def tearDown(self):
        self.sleep.stop()
        self.d.cleanup()

    def test_retry_then_close_on_describe(self):
        aws = FakeAWS(states={'i-1': 'running'}, terminate_ok=(False, False, True))
        self.assertTrue(burst.terminate_and_close(CFG, aws, self.led, ['i-1']))
        self.assertEqual(sum(1 for c in aws.calls if c[0] == 'terminate'), 3)
        self.assertTrue(self.led.entries()['a']['end'])

    def test_failure_leaves_entry_open(self):
        aws = FakeAWS(states={'i-1': 'running'}, terminate_ok=(False,))
        with mock.patch.object(burst, 'say'):
            self.assertFalse(burst.terminate_and_close(CFG, aws, self.led, ['i-1']))
        self.assertIsNone(self.led.entries()['a'].get('end'))

    def test_terminated_but_describe_still_running_stays_open(self):
        aws = FakeAWS(states={'i-1': 'running'})
        aws.terminate = lambda iids: True     # accepted, but describe hasn't caught up
        burst.terminate_and_close(CFG, aws, self.led, ['i-1'])
        self.assertIsNone(self.led.entries()['a'].get('end'))


class Launch(unittest.TestCase):
    def setUp(self):
        self.sleep = mock.patch.object(burst.time, 'sleep', lambda s: None)
        self.sleep.start()

    def tearDown(self):
        self.sleep.stop()

    def test_lost_response_found_by_token(self):
        aws = FakeAWS(run_ok=False, tokens={'tok': ['i-7']})
        self.assertEqual(burst.launch(aws, ['ec2', 'run-instances', '--client-token', 'tok'], 'tok'),
                         ('i-7', 'RequestLimitExceeded', False))
        self.assertEqual(sum(1 for c in aws.calls if c == ('ec2', 'run-instances')), 3)

    def test_nothing_launched(self):
        aws = FakeAWS(run_ok=False)
        self.assertEqual(burst.launch(aws, ['ec2', 'run-instances', '--client-token', 'tok'], 'tok')[0], None)


class RunBase(unittest.TestCase):
    """cmd_run up to and around the launch; everything after it is cut off by the test."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.cfg = dict(CFG, stateDir=self.d.name)
        self.led = burst.Ledger(self.d.name)
        self.setups = []
        self.patches = [mock.patch.object(burst, 'my_ip', lambda: '203.0.113.7'),
                        mock.patch.object(burst.time, 'sleep', lambda s: None),
                        mock.patch.object(burst, 'say'),
                        mock.patch.object(burst, 'setup_network',
                                          lambda cfg, aws: self.setups.append(len(aws.calls)) or 'network ready')]
        for p in self.patches:
            p.start()
        with open(burst.mode_path(self.cfg), 'w') as f:     # burst mode on
            json.dump({'by': 'test', 'at': burst.ts(burst.now())}, f)
        self.approve()                                      # and the instance's installs approved
        self.up = tempfile.mkdtemp(dir=self.d.name)
        open(os.path.join(self.up, 'f'), 'w').close()

    def launched(self, iid, lid=None):
        """The ledger records launching iid."""
        with self.led.locked():
            self.led.append(dict(entry(lid or iid, start=burst.now()), event='intent'))
            self.led.append({'event': 'launched', 'id': lid or iid, 'instance': iid})

    def approve(self, installs=None):
        burst.write_approval(self.cfg, {'by': 'test', 'at': burst.ts(burst.now()),
                                        'installs': installs or burst.instance_installs(self.cfg)})

    def tearDown(self):
        for p in self.patches:
            p.stop()
        for s in burst.STOP_SIGNALS:
            signal.signal(s, signal.SIG_DFL)
        self.d.cleanup()

    def opts(self, **kw):
        o = mock.Mock(hours=2.0, est_minutes=60.0, est_setup_minutes=0.0, kind='test job', up=None,
                      up_untracked=[self.up], cmd='true', setup=None,
                      results=None, results_gb=None, type=None, max_price=None, dry_run=False)
        for k, v in kw.items():
            setattr(o, k, v)
        return o

    def go(self, aws, **kw):
        with mock.patch.object(burst, 'AWS', lambda c: aws):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_run(self.cfg, self.opts(**kw))
        return cm.exception.code


class Run(RunBase):
    def test_refused_past_cap_before_any_mutating_call(self):
        with self.led.locked():   # $9.50 already counted, closed 1 h ago
            self.led.append(dict(entry('p', start=burst.now() - dt.timedelta(hours=5), price=1.8), event='intent'))
            self.led.append({'event': 'closed', 'id': 'p', 'end': burst.ts(burst.now() - dt.timedelta(hours=1))})
        self.assertGreater(burst.spend(self.cfg, self.led.entries(), burst.now()), 7)
        aws = FakeAWS()
        self.assertEqual(self.go(aws, hours=12, max_price=0.5), 1)
        self.assertEqual([c for c in aws.calls if c[0] == 'ec2'], [])
        self.assertNotIn('intent', [e.get('event') for e in self.led.events() if e.get('id') != 'p'])

    def test_signal_between_launch_and_record(self):
        aws = FakeAWS()

        def during_run(args):
            # The intent is on disk before EC2 is asked, and a signal now waits for the record.
            self.assertEqual([e['event'] for e in self.led.events()], ['intent'])
            os.kill(os.getpid(), signal.SIGINT)
        aws.on_run = during_run
        self.assertEqual(self.go(aws), 130)
        events = [e['event'] for e in self.led.events()]
        self.assertEqual(events[:2], ['intent', 'launched'])
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(events[-1], 'closed')

    def test_failed_cli_but_instance_exists_is_recorded_and_ended(self):
        aws = FakeAWS(run_ok=False)
        aws.on_run = lambda args: aws.tokens.setdefault(args[args.index('--client-token') + 1], ['i-late'])
        aws.states['i-late'] = 'running'
        self.assertEqual(self.go(aws), 1)
        ev = self.led.events()
        self.assertEqual([e['event'] for e in ev][:2], ['intent', 'launched'])
        self.assertEqual(ev[1]['instance'], 'i-late')
        self.assertIn(('terminate', ('i-late',)), aws.calls)

    def test_nothing_found_leaves_intent_counted(self):
        aws = FakeAWS(run_ok=False)
        self.assertEqual(self.go(aws), 1)
        self.assertEqual([e['event'] for e in self.led.events()], ['intent'])
        self.assertGreater(burst.spend(self.cfg, self.led.entries(), burst.now()), 0)

    def test_hours_bounds(self):
        self.assertEqual(self.go(FakeAWS(), hours=0), 2)
        self.assertEqual(self.go(FakeAWS(), hours=99), 2)


class Reap(unittest.TestCase):
    def test_targets(self):
        lv = [live('i-ok', deadline=at(14)), live('i-late', deadline=at(11, 50)), live('i-none', deadline=None),
              live('i-closed', deadline=at(14))]
        es = {i: dict(entry(i), instance=i) for i in ('i-ok', 'i-late', 'i-none', 'i-g')}
        es['c'] = dict(entry('c'), instance='i-closed', end=burst.ts(at(11)))
        self.assertEqual(burst.reap_targets(CFG, es, lv, at(12), False), ['i-late', 'i-none', 'i-closed'])
        self.assertEqual(len(burst.reap_targets(CFG, es, lv, at(12), True)), 4)
        self.assertEqual(burst.reap_targets(CFG, es, [live('i-g', deadline=at(11, 59))], at(12), False), [])

    def test_only_instances_the_ledger_recorded_launching_are_ever_targets(self):
        lv = [live('i-ours', deadline=at(11)), live('i-stray', deadline=at(11)), live('i-bare', deadline=None),
              live('i-adopted', deadline=at(11))]
        es = {'o': dict(entry('o'), instance='i-ours'),
              'adopt-i-adopted': dict(entry('adopt-i-adopted'), instance='i-adopted', adopted=True)}
        self.assertEqual(burst.reap_targets(CFG, es, lv, at(12), False), ['i-ours'])
        self.assertEqual(burst.reap_targets(CFG, es, lv, at(12), True), ['i-ours'])


class Ingress(unittest.TestCase):
    def test_only_the_exact_rule_survives(self):
        perms = [{'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22,
                  'IpRanges': [{'CidrIp': '203.0.113.7/32'}, {'CidrIp': '0.0.0.0/0'}],
                  'Ipv6Ranges': [{'CidrIpv6': '::/0'}]},
                 {'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 2222, 'IpRanges': [{'CidrIp': '203.0.113.7/32'}]},
                 {'IpProtocol': '-1', 'UserIdGroupPairs': [{'GroupId': 'sg-x'}], 'PrefixListIds': [{'PrefixListId': 'pl-1'}]}]
        revoke, have = burst.ingress_changes(perms, '203.0.113.7')
        self.assertTrue(have)
        self.assertEqual(len(revoke), 5)
        self.assertNotIn({'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22, 'IpRanges': [{'CidrIp': '203.0.113.7/32'}]}, revoke)
        self.assertFalse(burst.ingress_changes([], '203.0.113.7')[1])


class Instance(unittest.TestCase):
    def test_user_data(self):
        dl = at(14)
        u = burst.user_data(CFG, dl, '-----BEGIN KEY-----\nabc\n-----END KEY-----\n', 'ssh-ed25519 AAAA x',
                            'ssh-ed25519 LOGIN run')
        self.assertTrue(u.startswith('#cloud-config\n'))
        self.assertIn(f'"{int(dl.timestamp())}\\n"', u)
        self.assertIn('enable, --now, burst-deadline.timer', u)
        self.assertIn('OnBootSec=15s', u)
        self.assertIn('name: burst', u)
        self.assertNotIn('sudo', u)
        self.assertIn('ed25519_public: ssh-ed25519 AAAA x', u)
        self.assertIn('ssh_authorized_keys:\n  - ssh-ed25519 LOGIN run\n', u)    # the run's own login key

    def test_run_instances_args(self):
        e = entry()
        a = burst.run_instances_args(CFG, e, 'subnet-d', 'sg-1', 'UD')
        s = ' '.join(a)
        self.assertEqual(a[a.index('--client-token') + 1], 'a')
        self.assertIn('--instance-initiated-shutdown-behavior terminate', s)
        self.assertNotIn('iam-instance-profile', s)
        self.assertNotIn('--key-name', s)
        self.assertIn('HttpTokens=required', s)
        tags = {t['Key']: t['Value'] for t in json.loads(a[a.index('--tag-specifications') + 1])[0]['Tags']}
        self.assertEqual((tags['purpose'], tags['owner'], tags['burst:deadline']), ('frontier-burst', 'julien', e['deadline']))
        self.assertEqual(json.loads(a[a.index('--block-device-mappings') + 1])[0]['Ebs']['VolumeSize'], CFG['volumeGb'])

    def test_job_script_records_exit_and_time(self):
        s = burst.job_script('/home/burst/job', 'uv sync', 'echo hi')
        self.assertIn("bash -c 'uv sync' >> .burst/log", s)
        self.assertIn("bash -c 'echo hi' >> .burst/log", s)
        self.assertIn('.burst/exit.tmp && mv .burst/exit.tmp .burst/exit', s)

    def job(self, setup, cmd):
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(os.path.join(d, '.burst'))
            subprocess.run(['/bin/bash', '-c', burst.job_script(d, setup, cmd)], check=True)
            with open(os.path.join(d, '.burst', 'exit')) as f:
                return tuple(int(x) for x in f.read().split())

    def test_job_time_excludes_the_setup(self):
        rc, secs = self.job('sleep 2', 'exit 3')
        self.assertEqual(rc, 3)
        self.assertLessEqual(secs, 1)                 # the 2 s setup is overhead, not job time

    def test_a_failed_setup_records_its_exit_and_no_job_time(self):
        self.assertEqual(self.job('exit 7', 'sleep 5'), (7, 0))

    def test_no_setup(self):
        self.assertEqual(self.job(None, 'true')[0], 0)


class Uploads(unittest.TestCase):
    def test_tracked_only_and_excludes(self):
        with tempfile.TemporaryDirectory() as d:
            subprocess.run(['git', 'init', '-q', d], check=True)
            for f in ('a.py', 'apikey.txt', 'sub/.env', 'sub/b.txt', 'untracked.txt', 'keys/id_ed25519'):
                os.makedirs(os.path.dirname(os.path.join(d, f)), exist_ok=True)
                open(os.path.join(d, f), 'w').close()
            subprocess.run(['git', '-C', d, 'add', '-f', 'a.py', 'apikey.txt', 'sub/.env', 'sub/b.txt',
                            'keys/id_ed25519'], check=True)
            self.assertEqual(burst.upload_list(d, True, CFG['excludes']), ['a.py', 'sub/b.txt'])
            self.assertEqual(burst.upload_list(d, False, CFG['excludes']), ['a.py', 'sub/b.txt', 'untracked.txt'])

    def test_non_git_needs_untracked_flag(self):
        with tempfile.TemporaryDirectory() as d:
            with mock.patch.object(burst, 'die', side_effect=SystemExit(2)):
                with self.assertRaises(SystemExit):
                    burst.upload_list(d, True, CFG['excludes'])

    def test_dest(self):
        self.assertEqual(burst.dest_of('/x/repo', '/x/repo'), ('/x/repo', 'repo'))
        self.assertEqual(burst.dest_of('/x/repo:engine', '/x/repo:engine'), ('/x/repo', 'engine'))
        with mock.patch.object(burst, 'die', side_effect=SystemExit(2)):
            with self.assertRaises(SystemExit):
                burst.dest_of('/x:../up', '/x:../up')


class EndTime(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.led = burst.Ledger(self.d.name)
        with self.led.locked():
            self.led.append(dict(entry(hours=1.0), event='intent'))
            self.led.append({'event': 'launched', 'id': 'a', 'instance': 'i-1'})

    def tearDown(self):
        self.d.cleanup()

    def test_late_reconcile_uses_ec2_end_time(self):
        with self.led.locked():
            burst.reconcile(CFG, FakeAWS(states={'i-1': 'terminated'}, ended={'i-1': at(12, 40)}), self.led, at(22))
        self.assertEqual(self.led.entries()['a']['end'], burst.ts(at(12, 40)))

    def test_late_reconcile_without_end_time_stops_at_deadline(self):
        with self.led.locked():
            burst.reconcile(CFG, FakeAWS(states={'i-1': 'terminated'}), self.led, at(22))
        e = self.led.entries()['a']
        self.assertEqual(e['end'], e['deadline'])
        self.assertAlmostEqual(burst.charge(CFG, e, at(22)), burst.charge(CFG, entry(hours=1.0), T0))

    def test_transition_time(self):
        self.assertEqual(burst.transition_time('User initiated (2026-10-24 12:40:05 GMT)'),
                         dt.datetime(2026, 10, 24, 12, 40, 5, tzinfo=UTC))
        self.assertIsNone(burst.transition_time(''))


class FakeBox:
    def __init__(self, replies, cap_mb=50):
        self.cfg = dict(CFG, logCapMb=cap_mb)
        self.job = '/home/burst/job'
        self.replies = list(replies)
        self.scripts = []

    def run(self, script, stdin=None, capture=False, check=True):
        self.scripts.append(script)
        rc, out = self.replies.pop(0)
        return mock.Mock(returncode=rc, stdout=out)


class Poll(unittest.TestCase):
    def setUp(self):
        self.p = [mock.patch.object(burst.time, 'sleep', lambda s: None), mock.patch.object(burst, 'say'),
                  mock.patch.object(burst.sys, 'stderr', mock.Mock())]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()

    def far(self):
        return burst.now() + dt.timedelta(hours=1)

    def test_finishes(self):
        box = FakeBox([(0, b'---\nhello\n'), (0, b'0 42\n---\n')])
        self.assertEqual(burst.poll_job(box, self.far(), lambda: None, lambda: None), (0, 42))
        self.assertIn('tail -c +7 ', box.scripts[1])

    def test_instance_gone_fails_fast(self):
        aws = FakeAWS(states={'i-1': 'terminated'}, ended={'i-1': at(12)})
        box = FakeBox([])
        with self.assertRaises(RuntimeError) as cm:
            burst.poll_job(box, self.far(), burst.instance_alive(aws, 'i-1'), lambda: None)
        self.assertIn('terminated', str(cm.exception))
        self.assertEqual(box.scripts, [])

    def test_ssh_failures_reopen_ingress(self):
        calls = []
        box = FakeBox([(255, b''), (255, b''), (255, b''), (0, b'3 9\n---\n')])
        self.assertEqual(burst.poll_job(box, self.far(), lambda: None, lambda: calls.append(1)), (3, 9))
        self.assertEqual(calls, [1])

    def test_log_cap(self):
        box = FakeBox([(0, b'---\n' + b'x' * 20), (0, b'0 1\n---\n')], cap_mb=0.00001)   # cap of 10 bytes
        burst.poll_job(box, self.far(), lambda: None, lambda: None)
        self.assertEqual(box.scripts[1].split('---; ')[1], 'true')


class ZoneFallback(RunBase):
    def test_definite_error_marks_failed_and_tries_next_zone(self):
        class Launches(FakeAWS):
            def __call__(self, *a):
                return {} if a[:2] == ('ec2', 'wait') else FakeAWS.__call__(self, *a)

            def describe(self, iid):
                return {'PublicIpAddress': '198.51.100.1'}
        aws = Launches(zones=('us-west-2d', 'us-west-2a'),
                       run_errors={'subnet-d': 'An error occurred (InsufficientInstanceCapacity) when calling'})
        # stop the run right after the launch: the instance is then terminated and closed
        with mock.patch.object(burst, 'Box', side_effect=RuntimeError('stop here')):
            self.assertEqual(self.go(aws), 1)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        ev = self.led.events()
        self.assertEqual([e['event'] for e in ev][:4], ['intent', 'failed', 'intent', 'launched'])
        self.assertEqual((ev[0]['zone'], ev[2]['zone']), ('us-west-2d', 'us-west-2a'))
        self.assertEqual(burst.spend(self.cfg, burst.fold(ev[:2]), burst.now()), 0)

    def test_every_zone_definite_fails_cleanly(self):
        aws = FakeAWS(zones=('us-west-2d',), run_errors={'subnet-d': 'SpotMaxPriceTooLow'})
        self.assertEqual(self.go(aws), 1)
        self.assertEqual([e['event'] for e in self.led.events()], ['intent', 'failed'])
        self.assertIn(('ec2', 'run-instances'), aws.calls)
        self.assertEqual(sum(1 for c in aws.calls if c == ('ec2', 'run-instances')), 1)   # no retries on a definite error

    def test_results_default_outside_the_repo(self):
        box = mock.Mock()
        with self.led.locked():
            self.led.append(dict(entry('r'), event='intent'))
        with mock.patch.object(burst, 'results_size_gb', return_value=0.1), \
                mock.patch.object(burst, 'download') as dl:
            burst.fetch_results(self.cfg, self.led, box, 'r', 'out', 'i-5')
        self.assertEqual(dl.call_args[0][2], os.path.join(self.d.name, 'results', 'i-5'))


class DryRunNoNetwork(RunBase):
    def dry(self, **kw):
        aws = FakeAWS()
        aws.network = lambda: None
        aws.call = lambda *a, dry=False: burst.Res(True, None, 'DryRunOperation')
        with mock.patch.object(burst, 'stand_in_network', return_value=dict(FakeAWS().network(), standIn=True)):
            return self.go(aws, dry_run=True, **kw)

    def test_missing_network_is_set_up_by_the_real_run(self):
        self.assertEqual(self.dry(), 0)
        self.assertTrue(any('sets it up first' in str(c) for c in burst.say.call_args_list))
        self.assertEqual(self.setups, [])                       # a dry run sets nothing up

    def test_dry_run_with_burst_mode_off_would_refuse(self):
        os.remove(burst.mode_path(self.cfg))
        self.assertEqual(self.dry(), 1)
        self.assertTrue(any('burst mode is off' in str(c) for c in burst.say.call_args_list))

    def test_dry_run_of_a_small_job_would_refuse(self):
        self.assertEqual(self.dry(est_minutes=1.0), 1)


class FakeCloud:
    """A small EC2 for setup and teardown. Each resource keeps its tags, describe-* honours the filters
    burst passes, create-vpc makes the main route table, `default` group and default ACL EC2 makes,
    and delete-vpc fails while anything else is left in the VPC. calls lists (op, dry) for every call."""
    KINDS = {'describe-vpcs': ('vpcs', 'Vpcs'), 'describe-internet-gateways': ('igws', 'InternetGateways'),
             'describe-route-tables': ('rts', 'RouteTables'), 'describe-subnets': ('subnets', 'Subnets'),
             'describe-security-groups': ('sgs', 'SecurityGroups'),
             'describe-network-interfaces': ('enis', 'NetworkInterfaces'),
             'describe-network-acls': ('nacls', 'NetworkAcls'), 'describe-vpc-endpoints': ('endpoints', 'VpcEndpoints'),
             'describe-nat-gateways': ('nats', 'NatGateways'),
             'describe-egress-only-internet-gateways': ('eigws', 'EgressOnlyInternetGateways'),
             'describe-vpn-gateways': ('vgws', 'VpnGateways'),
             'describe-vpc-peering-connections': ('peerings', 'VpcPeeringConnections')}

    def __init__(self, cfg):
        self.cfg = cfg
        self.r = {k: [] for k, _ in self.KINDS.values()}
        self.instances = []
        self.calls = []
        self.fail = {}          # op -> error text for its next real call
        self.n = 0

    network = burst.AWS.network

    def check_account(self):
        pass

    def tag_filters(self):
        return burst.tag_filters(self.cfg['tags'])

    def live_instances(self):
        return []

    def find_by_token(self, token):
        return []

    def nid(self, p):
        self.n += 1
        return f'{p}-{self.n}'

    def find(self, kind, key, rid):
        return next(x for x in self.r[kind] if x[key] == rid)

    @staticmethod
    def match(res, name, values):
        vs = values.split(',')
        tags = {t['Key']: t['Value'] for t in res.get('Tags', [])}
        if name.startswith('tag:'):
            return tags.get(name[4:]) in vs
        if name == 'attachment.vpc-id':
            return any(a.get('VpcId') in vs for a in res.get('Attachments', res.get('VpcAttachments', [])))
        if name == 'association.subnet-id':
            return any(a.get('SubnetId') in vs for a in res.get('Associations', []))
        if name.endswith('-vpc-info.vpc-id'):
            return res[{'requester': 'RequesterVpcInfo', 'accepter': 'AccepterVpcInfo'}[name.split('-')[0]]]['VpcId'] in vs
        field = {'vpc-id': 'VpcId', 'group-name': 'GroupName', 'internet-gateway-id': 'InternetGatewayId',
                 'route-table-id': 'RouteTableId'}[name]
        return res.get(field) in vs

    def describe(self, a):
        kind, out = self.KINDS[a[1]]
        flt = []
        for i, x in enumerate(a):
            if x in ('--filters', '--filter'):
                flt = [f for f in a[i + 1:] if str(f).startswith('Name=')]
        found = [x for x in self.r[kind]
                 if all(self.match(x, *f[len('Name='):].split(',Values=', 1)) for f in flt)]
        return {out: [json.loads(json.dumps(x)) for x in found]}

    def call(self, *a, dry=False):
        self.calls.append((a[1], dry))
        if dry:
            return burst.Res(True, None, 'DryRunOperation')
        try:
            return burst.Res(True, self.do(*a), '')
        except RuntimeError as e:
            return burst.Res(False, None, str(e))

    def __call__(self, *a):
        if not a[1].startswith('describe-'):
            self.calls.append((a[1], False))
        return self.do(*a)

    def do(self, *a):
        op = a[1]
        if op in self.fail:
            raise RuntimeError(self.fail.pop(op))
        arg = lambda k: a[a.index(k) + 1]
        tags = (lambda: json.loads(arg('--tag-specifications'))[0]['Tags'])
        if op == 'describe-instances':
            states = [f.split('=')[-1].split(',') for f in a if str(f).startswith('Name=instance-state-name')][0]
            return {'Reservations': [{'Instances': [{'InstanceId': i, 'State': {'Name': st}}]}
                                     for i, st in self.instances if st in states]}
        if op.startswith('describe-'):
            return self.describe(a)
        if op == 'create-vpc':
            v = {'VpcId': self.nid('vpc'), 'CidrBlock': arg('--cidr-block'), 'OwnerId': self.cfg['account'],
                 'IsDefault': False, 'Tags': tags()}
            self.r['vpcs'].append(v)
            self.r['rts'].append({'RouteTableId': self.nid('rtb-main'), 'VpcId': v['VpcId'], 'Routes': [], 'Tags': [],
                                  'Associations': [{'Main': True, 'RouteTableAssociationId': self.nid('rtbassoc-main')}]})
            self.r['sgs'].append({'GroupId': self.nid('sg-default'), 'GroupName': 'default', 'VpcId': v['VpcId'],
                                  'IpPermissions': [], 'Tags': []})
            self.r['nacls'].append({'NetworkAclId': self.nid('acl'), 'VpcId': v['VpcId'], 'IsDefault': True})
            return {'Vpc': v}
        if op == 'create-internet-gateway':
            g = {'InternetGatewayId': self.nid('igw'), 'Attachments': [], 'Tags': tags()}
            self.r['igws'].append(g)
            return {'InternetGateway': g}
        if op == 'attach-internet-gateway':
            self.find('igws', 'InternetGatewayId', arg('--internet-gateway-id'))['Attachments'] = [
                {'VpcId': arg('--vpc-id'), 'State': 'available'}]
            return {}
        if op == 'detach-internet-gateway':
            self.find('igws', 'InternetGatewayId', arg('--internet-gateway-id'))['Attachments'] = []
            return {}
        if op == 'create-route-table':
            t = {'RouteTableId': self.nid('rtb'), 'VpcId': arg('--vpc-id'), 'Routes': [], 'Associations': [], 'Tags': tags()}
            self.r['rts'].append(t)
            return {'RouteTable': t}
        if op in ('create-route', 'replace-route'):
            t = self.find('rts', 'RouteTableId', arg('--route-table-id'))
            t['Routes'] = [x for x in t['Routes'] if x['DestinationCidrBlock'] != arg('--destination-cidr-block')] + [
                {'DestinationCidrBlock': arg('--destination-cidr-block'), 'GatewayId': arg('--gateway-id'), 'State': 'active'}]
            return {}
        if op == 'create-subnet':
            s = {'SubnetId': self.nid('subnet'), 'VpcId': arg('--vpc-id'), 'AvailabilityZone': arg('--availability-zone'),
                 'CidrBlock': arg('--cidr-block'), 'MapPublicIpOnLaunch': False, 'Tags': tags()}
            self.r['subnets'].append(s)
            return {'Subnet': s}
        if op == 'modify-subnet-attribute':
            self.find('subnets', 'SubnetId', arg('--subnet-id'))['MapPublicIpOnLaunch'] = True
            return {}
        if op == 'associate-route-table':
            sid = arg('--subnet-id')
            for t in self.r['rts']:
                t['Associations'] = [x for x in t['Associations'] if x.get('SubnetId') != sid]
            self.find('rts', 'RouteTableId', arg('--route-table-id'))['Associations'].append(
                {'SubnetId': sid, 'RouteTableId': arg('--route-table-id'), 'RouteTableAssociationId': self.nid('rtbassoc')})
            return {}
        if op in ('replace-route-table-association', 'disassociate-route-table'):
            aid = arg('--association-id')
            old = [x for t in self.r['rts'] for x in t['Associations'] if x['RouteTableAssociationId'] == aid][0]
            for t in self.r['rts']:
                t['Associations'] = [x for x in t['Associations'] if x['RouteTableAssociationId'] != aid]
            if op == 'replace-route-table-association':
                self.find('rts', 'RouteTableId', arg('--route-table-id'))['Associations'].append(
                    dict(old, RouteTableId=arg('--route-table-id')))
            return {}
        if op == 'create-security-group':
            g = {'GroupId': self.nid('sg'), 'GroupName': arg('--group-name'), 'VpcId': arg('--vpc-id'),
                 'IpPermissions': [], 'Tags': tags()}
            self.r['sgs'].append(g)
            return {'GroupId': g['GroupId']}
        if op == 'authorize-security-group-ingress':
            self.find('sgs', 'GroupId', arg('--group-id'))['IpPermissions'].append(
                {'IpProtocol': 'tcp', 'FromPort': 22, 'ToPort': 22, 'IpRanges': [{'CidrIp': arg('--cidr')}]})
            return {}
        if op == 'revoke-security-group-ingress':
            return {}
        for o, kind, key, idarg in (('delete-security-group', 'sgs', 'GroupId', '--group-id'),
                                    ('delete-subnet', 'subnets', 'SubnetId', '--subnet-id'),
                                    ('delete-route-table', 'rts', 'RouteTableId', '--route-table-id'),
                                    ('delete-internet-gateway', 'igws', 'InternetGatewayId', '--internet-gateway-id')):
            if op == o:
                self.r[kind] = [x for x in self.r[kind] if x[key] != arg(idarg)]
                return {}
        if op == 'delete-vpc':
            vid = arg('--vpc-id')
            left = [x for k in ('subnets', 'enis', 'endpoints') for x in self.r[k] if x['VpcId'] == vid]
            left += [t for t in self.r['rts'] if t['VpcId'] == vid and not any(x.get('Main') for x in t['Associations'])]
            left += [g for g in self.r['sgs'] if g['VpcId'] == vid and g['GroupName'] != 'default']
            left += [g for g in self.r['igws'] if any(x['VpcId'] == vid for x in g['Attachments'])]
            if left:
                raise RuntimeError('DependencyViolation')
            for k in ('vpcs', 'rts', 'sgs', 'nacls'):
                self.r[k] = [x for x in self.r[k] if x['VpcId'] != vid]
            return {}
        raise AssertionError(op)

    def complete(self):
        """Whether the recorded network is whole: every configured subnet public and routed to the
        attached gateway, and the group allowing this machine."""
        rec = burst.load_record(self.cfg)
        if not rec or not rec.get('vpc') or not rec.get('sg'):
            return False
        rt = [t for t in self.r['rts'] if t['RouteTableId'] == rec['routeTable']]
        igw = [g for g in self.r['igws'] if g['InternetGatewayId'] == rec['igw']]
        if not (rt and igw and igw[0]['Attachments'] == [{'VpcId': rec['vpc'], 'State': 'available'}]):
            return False
        route = {x['DestinationCidrBlock']: x['GatewayId'] for x in rt[0]['Routes']}
        subs = {s['SubnetId']: s for s in self.r['subnets'] if s['VpcId'] == rec['vpc']}
        routed = {x.get('SubnetId') for x in rt[0]['Associations']}
        return (route.get('0.0.0.0/0') == rec['igw'] and set(rec['subnets']) == set(self.cfg['subnets'])
                and all(x['id'] in subs and subs[x['id']]['MapPublicIpOnLaunch'] and x['id'] in routed
                        for x in rec['subnets'].values()))


class NetBase(unittest.TestCase):
    """A temporary stateDir, so the identity record lives there, and this machine at 203.0.113.7."""

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.cfg = dict(CFG, stateDir=self.d.name)
        self.p = [mock.patch.object(burst, 'my_ip', lambda: '203.0.113.7'),
                  mock.patch.object(burst, 'reaper_loaded', return_value=False), mock.patch.object(burst, 'say')]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.d.cleanup()

    def built(self):
        cloud = FakeCloud(self.cfg)
        burst.setup_network(self.cfg, cloud)
        cloud.calls.clear()
        return cloud

    def rec(self):
        return burst.load_record(self.cfg)

    def mutating(self, cloud):
        return [op for op, dry in cloud.calls if not dry and not op.startswith('describe-')]


class Init(NetBase):
    def test_fresh_setup_records_every_id_and_tags_each_resource_with_the_nonce(self):
        cloud = self.built()
        self.assertTrue(cloud.complete())
        rec = self.rec()
        self.assertEqual((rec['account'], rec['region'], rec['cidr']), (CFG['account'], CFG['region'], CFG['vpcCidr']))
        want = burst.net_tags(self.cfg, rec)
        for kind, key, rid in (('vpcs', 'VpcId', rec['vpc']), ('igws', 'InternetGatewayId', rec['igw']),
                               ('rts', 'RouteTableId', rec['routeTable']), ('sgs', 'GroupId', rec['sg'])):
            self.assertTrue(burst.has_tags(cloud.find(kind, key, rid), want), kind)
        self.assertEqual({az: x['cidr'] for az, x in rec['subnets'].items()}, CFG['subnets'])

    def test_rerun_repairs_a_partial_init(self):
        cloud = self.built()
        rec = self.rec()
        rt = cloud.find('rts', 'RouteTableId', rec['routeTable'])
        main = [t for t in cloud.r['rts'] if t['RouteTableId'] != rec['routeTable']][0]
        rt['Routes'] = []                                                # create-route never ran
        sb = rec['subnets']['us-west-2b']['id']
        rt['Associations'] = [x for x in rt['Associations'] if x['SubnetId'] != sb]
        main['Associations'].append({'SubnetId': sb, 'RouteTableId': main['RouteTableId'],
                                     'RouteTableAssociationId': 'rtbassoc-main'})   # landed on the main table
        cloud.find('subnets', 'SubnetId', rec['subnets']['us-west-2c']['id'])['MapPublicIpOnLaunch'] = False
        cloud.r['subnets'] = [s for s in cloud.r['subnets'] if s['SubnetId'] != rec['subnets']['us-west-2d']['id']]
        self.assertFalse(cloud.complete())
        burst.setup_network(self.cfg, cloud)
        self.assertTrue(cloud.complete())
        ops = self.mutating(cloud)
        self.assertIn('replace-route-table-association', ops)
        self.assertNotIn('create-vpc', ops)
        self.assertEqual(ops.count('create-subnet'), 1)

    def test_wrong_default_route_replaced(self):
        cloud = self.built()
        cloud.find('rts', 'RouteTableId', self.rec()['routeTable'])['Routes'] = [
            {'DestinationCidrBlock': '0.0.0.0/0', 'GatewayId': 'igw-elsewhere', 'State': 'active'}]
        burst.setup_network(self.cfg, cloud)
        self.assertTrue(cloud.complete())

    def test_a_setup_that_stops_partway_has_recorded_what_it_made(self):
        cloud = FakeCloud(self.cfg)
        cloud.fail['create-security-group'] = 'RequestLimitExceeded'
        with self.assertRaises(RuntimeError):
            burst.setup_network(self.cfg, cloud)
        rec = self.rec()
        self.assertEqual(len(rec['subnets']), len(CFG['subnets']))
        self.assertTrue(rec['vpc'] and rec['igw'] and rec['routeTable'])
        burst.setup_network(self.cfg, cloud)
        self.assertTrue(cloud.complete())
        self.assertEqual(len(cloud.r['vpcs']), 1)

    def test_a_recorded_vpc_that_is_gone_is_made_again_keeping_the_gateway(self):
        cloud = self.built()
        rec = self.rec()
        cloud.find('igws', 'InternetGatewayId', rec['igw'])['Attachments'] = []
        for k in ('vpcs', 'rts', 'sgs', 'nacls', 'subnets'):
            cloud.r[k] = [x for x in cloud.r[k] if x['VpcId'] != rec['vpc']]
        burst.setup_network(self.cfg, cloud)
        self.assertTrue(cloud.complete())
        self.assertNotEqual(self.rec()['vpc'], rec['vpc'])
        self.assertEqual(self.rec()['igw'], rec['igw'])

    def test_setup_refuses_a_burst_tagged_network_no_record_names(self):
        cloud = self.built()
        os.remove(burst.record_path(self.cfg))
        with self.assertRaises(RuntimeError) as cm:
            burst.setup_network(self.cfg, cloud)
        self.assertIn("doesn't name them", str(cm.exception))
        self.assertEqual(self.mutating(cloud), [])

    def test_setup_refuses_a_record_from_another_account(self):
        cloud = self.built()
        burst.save_record(self.cfg, dict(self.rec(), account='257498453293'))
        with self.assertRaises(RuntimeError) as cm:
            burst.setup_network(self.cfg, cloud)
        self.assertIn('257498453293', str(cm.exception))
        self.assertEqual(self.mutating(cloud), [])

    def test_setup_refuses_a_burst_tagged_vpc_beside_the_recorded_one(self):
        cloud = self.built()
        cloud.r['vpcs'].append({'VpcId': 'vpc-x', 'CidrBlock': CFG['vpcCidr'], 'OwnerId': CFG['account'],
                                'Tags': [{'Key': k, 'Value': v} for k, v in CFG['tags'].items()]})
        with self.assertRaises(RuntimeError) as cm:
            burst.setup_network(self.cfg, cloud)
        self.assertIn('vpc-x', str(cm.exception))
        self.assertEqual(self.mutating(cloud), [])

    def test_setup_refuses_a_recorded_resource_that_lost_its_tags(self):
        for kind, key, field in (('vpcs', 'VpcId', 'vpc'), ('igws', 'InternetGatewayId', 'igw'),
                                 ('rts', 'RouteTableId', 'routeTable')):
            with self.subTest(kind):
                cloud = self.built()
                rec = self.rec()
                cloud.find(kind, key, rec[field])['Tags'] = [{'Key': 'Name', 'Value': 'frontier-burst'}]
                with self.assertRaises(RuntimeError) as cm:
                    burst.setup_network(self.cfg, cloud)
                self.assertIn(rec[field], str(cm.exception))
                self.assertEqual(self.mutating(cloud), [])
                self.assertEqual(self.rec(), rec)                          # the record is not overwritten
                os.remove(burst.record_path(self.cfg))

    def test_a_run_launches_only_into_recorded_subnets(self):
        cloud = self.built()
        vpc = self.rec()['vpc']
        cloud.r['subnets'].append({'SubnetId': 'subnet-x', 'VpcId': vpc, 'AvailabilityZone': 'us-west-2a',
                                   'CidrBlock': '10.231.64.0/20', 'Tags': []})
        net = cloud.network()
        self.assertNotIn('subnet-x', net['subnets'].values())
        self.assertEqual(net['sg']['GroupId'], self.rec()['sg'])


class SetupDryRun(NetBase):
    def plan(self, cloud):
        cloud.calls.clear()
        before = open(burst.record_path(self.cfg)).read()
        with mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit) as cm:
                burst.plan_dry_run(self.cfg, cloud)
        self.assertEqual(open(burst.record_path(self.cfg)).read(), before)      # the record stays as it was
        return cm.exception.code, [str(c) for c in pr.call_args_list]

    def test_complete_network_plans_nothing(self):
        cloud = self.built()
        rc, out = self.plan(cloud)
        self.assertEqual((rc, self.mutating(cloud), [op for op, dry in cloud.calls if dry]), (0, [], []))
        self.assertTrue(any(f'exists: vpc {self.rec()["vpc"]}' in o for o in out))
        self.assertTrue(any('nothing to change' in o for o in out))

    def test_plans_only_what_is_missing_and_changes_nothing(self):
        cloud = self.built()
        rec = self.rec()
        cloud.find('rts', 'RouteTableId', rec['routeTable'])['Routes'] = []
        cloud.r['subnets'] = [s for s in cloud.r['subnets'] if s['SubnetId'] != rec['subnets']['us-west-2d']['id']]
        rc, out = self.plan(cloud)
        self.assertEqual(rc, 0)
        self.assertEqual(self.mutating(cloud), [])                          # no real create or repair ran
        self.assertEqual(sorted({op for op, dry in cloud.calls if dry}), ['create-route', 'create-subnet'])
        self.assertTrue(any('would modify-subnet-attribute (new subnet in us-west-2d)' in o for o in out))
        self.assertTrue(any('would associate-route-table' in o and 'new subnet in us-west-2d' in o for o in out))
        self.assertFalse(cloud.complete())

    def test_missing_vpc_falls_back_to_the_stand_in_dry_run(self):
        empty = lambda *a: {'describe-vpcs': {'Vpcs': []}, 'describe-internet-gateways': {'InternetGateways': []}}[a[1]]
        with mock.patch.object(burst, 'AWS', lambda c: mock.Mock(network=lambda: None, side_effect=empty)), \
                mock.patch.object(burst, 'init_dry_run', return_value=None) as stand_in, \
                mock.patch.object(burst, 'plan_dry_run', side_effect=AssertionError('no plan')):
            burst.cmd_init(self.cfg, mock.Mock(dry_run=True))
        self.assertTrue(stand_in.called)


class Reaper(unittest.TestCase):
    def test_install_and_uninstall(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(CFG)
            paths = ('lbl', os.path.join(os.path.dirname(burst.__file__), 'ai.frontier-burst.reaper.plist'),
                     os.path.join(d, 'LaunchAgents', 'lbl.plist'), os.path.join(d, 'Logs'))
            runs = []

            def fake_run(cmd, **kw):
                runs.append(cmd)
                return mock.Mock(returncode=1 if cmd[1] == 'print' else 0, stderr='')
            with mock.patch.object(burst, 'reaper_paths', return_value=paths), \
                    mock.patch.object(burst.subprocess, 'run', side_effect=fake_run):
                burst.install_reaper(cfg)
                self.assertTrue(os.path.isdir(paths[3]))
                self.assertTrue(os.path.isfile(paths[2]))
                self.assertIn(['launchctl', 'bootstrap', f'gui/{os.getuid()}', paths[2]], runs)
                burst.uninstall_reaper(cfg)
                self.assertFalse(os.path.exists(paths[2]))


class NetworkLimits(unittest.TestCase):
    def test_user_data_limits_the_job_user(self):
        u = burst.user_data(CFG, at(14), 'k', 'ssh-ed25519 AAAA x', 'ssh-ed25519 LOGIN run')
        self.assertNotIn('packages:', u)                   # the one nftables install is the approved command
        self.assertLess(u.index(f'[sh, -c, "{burst.NFT_INSTALL}"]'), u.index('[nft, -f, /etc/burst.nft]'))
        rules = burst.nft_rules(CFG)
        self.assertIn('meta skuid "burst" ip daddr 169.254.169.254 reject', rules)
        self.assertIn(f'quota over {int(CFG["jobEgressGb"] * 1e9)} bytes reject', rules)


class Teardown(NetBase):
    def go(self, cloud, dry=False):
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch('builtins.print'):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_teardown(self.cfg, mock.Mock(dry_run=dry))
        return cm.exception.code

    def neighbours(self, cloud):
        """What teardown must leave alone: the default VPC and an untagged gateway."""
        cloud.r['vpcs'].append({'VpcId': 'vpc-def', 'IsDefault': True, 'CidrBlock': '172.31.0.0/16',
                                'OwnerId': CFG['account'], 'Tags': []})
        cloud.r['igws'].append({'InternetGatewayId': 'igw-other', 'Attachments': [{'VpcId': 'vpc-def'}], 'Tags': []})

    def test_deletes_only_the_recorded_network_in_dependency_order(self):
        cloud = self.built()
        self.neighbours(cloud)
        rec = self.rec()
        steps, blockers = burst.teardown_plan(self.cfg, cloud)
        self.assertEqual(blockers, [])
        ops = [c[1] for _, _, c in steps]
        self.assertEqual(ops, ['delete-security-group'] + ['disassociate-route-table'] * 4 + ['delete-subnet'] * 4
                         + ['delete-route-table', 'detach-internet-gateway', 'delete-internet-gateway', 'delete-vpc'])
        self.assertEqual([rid for _, rid, c in steps if c[1] == 'delete-vpc'], [rec['vpc']])
        self.assertEqual(self.go(cloud), 0)
        self.assertEqual([v['VpcId'] for v in cloud.r['vpcs']], ['vpc-def'])
        self.assertEqual([g['InternetGatewayId'] for g in cloud.r['igws']], ['igw-other'])
        self.assertIsNone(self.rec())

    def test_idempotent(self):
        cloud = self.built()
        self.assertEqual(self.go(cloud), 0)
        cloud.calls.clear()
        self.assertEqual(self.go(cloud), 0)
        self.assertEqual(self.mutating(cloud), [])

    def test_a_teardown_that_stops_partway_keeps_the_record_and_a_rerun_finishes(self):
        cloud = self.built()
        cloud.fail['delete-vpc'] = 'RequestLimitExceeded'
        with mock.patch.object(burst, 'die', side_effect=SystemExit(1)):
            self.assertEqual(self.go(cloud), 1)
        self.assertIsNotNone(self.rec())
        self.assertEqual(self.go(cloud), 0)
        self.assertEqual(cloud.r['vpcs'], [])
        self.assertIsNone(self.rec())

    def test_dry_run_changes_nothing(self):
        cloud = self.built()
        self.assertEqual(self.go(cloud, dry=True), 0)
        self.assertEqual(self.mutating(cloud), [])
        self.assertTrue(any(dry for _, dry in cloud.calls))
        self.assertIsNotNone(self.rec())

    def test_no_record_and_nothing_tagged_is_nothing_to_do(self):
        self.assertEqual(self.go(FakeCloud(self.cfg)), 0)

    def test_refuses_with_a_live_instance(self):
        for st in ('pending', 'running', 'shutting-down', 'stopping', 'stopped'):
            cloud = self.built()
            cloud.instances = [('i-1', st)]
            self.assertEqual(self.go(cloud), 1)
            self.assertEqual(self.mutating(cloud), [])
            os.remove(burst.record_path(self.cfg))

    def refuses(self, change, named):
        """After `change(cloud, rec)`, teardown and its dry run refuse before any delete, naming `named`."""
        cloud = self.built()
        rec = self.rec()
        change(cloud, rec)
        steps, blockers = burst.teardown_plan(self.cfg, cloud)
        self.assertTrue(any(named in b for b in blockers), blockers)
        self.assertEqual(self.go(cloud, dry=True), 1)
        self.assertEqual(self.go(cloud), 1)
        self.assertEqual(self.mutating(cloud), [])
        if os.path.exists(burst.record_path(self.cfg)):
            os.remove(burst.record_path(self.cfg))

    def test_every_refusal_path(self):
        def find(c, kind, key, rid):
            return c.find(kind, key, rid)

        def tag(c, kind, key, rid, tags):
            find(c, kind, key, rid)['Tags'] = tags

        def other_tagged_vpc(c, r):
            c.r['vpcs'].append({'VpcId': 'vpc-x', 'CidrBlock': CFG['vpcCidr'], 'OwnerId': CFG['account'],
                                'Tags': [{'Key': k, 'Value': v} for k, v in CFG['tags'].items()]})

        def in_vpc(kind, res):
            return lambda c, r: c.r[kind].append(dict(res, VpcId=r['vpc']))
        cases = {
            'no record, burst-tagged network': (lambda c, r: os.remove(burst.record_path(self.cfg)), 'is not in the identity record'),
            'record for another account': (lambda c, r: burst.save_record(self.cfg, dict(r, account='257498453293')), '257498453293'),
            'record for another region': (lambda c, r: burst.save_record(self.cfg, dict(r, region='us-east-1')), 'us-east-1'),
            'a second burst-tagged VPC': (other_tagged_vpc, 'VPC vpc-x is not in the identity record'),
            'a second burst-tagged gateway': (lambda c, r: c.r['igws'].append({'InternetGatewayId': 'igw-x', 'Attachments': [], 'Tags': [
                {'Key': k, 'Value': v} for k, v in CFG['tags'].items()]}), 'igw-x is not in the identity record'),
            'VPC CIDR': (lambda c, r: find(c, 'vpcs', 'VpcId', r['vpc']).update(CidrBlock='10.9.0.0/16'), 'CidrBlock'),
            'VPC owner': (lambda c, r: find(c, 'vpcs', 'VpcId', r['vpc']).update(OwnerId='111111111111'), 'OwnerId'),
            'VPC nonce': (lambda c, r: burst.save_record(self.cfg, dict(r, nonce='0' * 32)), 'nonce'),
            'subnet CIDR': (lambda c, r: find(c, 'subnets', 'SubnetId', r['subnets']['us-west-2a']['id']).update(CidrBlock='10.231.200.0/24'), 'CidrBlock'),
            'subnet zone': (lambda c, r: find(c, 'subnets', 'SubnetId', r['subnets']['us-west-2a']['id']).update(AvailabilityZone='us-west-2z'), 'AvailabilityZone'),
            'subnet tags': (lambda c, r: tag(c, 'subnets', 'SubnetId', r['subnets']['us-west-2b']['id'], []), 'nonce'),
            'group name': (lambda c, r: find(c, 'sgs', 'GroupId', r['sg']).update(GroupName='renamed'), 'GroupName'),
            'route table tags': (lambda c, r: tag(c, 'rts', 'RouteTableId', r['routeTable'], []), 'nonce'),
            'gateway tags': (lambda c, r: tag(c, 'igws', 'InternetGatewayId', r['igw'], []), 'nonce'),
            'gateway on another VPC': (lambda c, r: find(c, 'igws', 'InternetGatewayId', r['igw']).update(
                Attachments=[{'VpcId': 'vpc-def'}]), 'attached to vpc-def'),
            'unrecorded subnet': (in_vpc('subnets', {'SubnetId': 'subnet-x', 'AvailabilityZone': 'us-west-2a',
                                                     'CidrBlock': '10.231.64.0/20', 'Tags': []}), 'subnet-x'),
            'unrecorded route table': (in_vpc('rts', {'RouteTableId': 'rtb-x', 'Routes': [], 'Associations': [], 'Tags': []}), 'rtb-x'),
            'unrecorded security group': (in_vpc('sgs', {'GroupId': 'sg-x', 'GroupName': 'other', 'IpPermissions': [],
                                                         'Tags': []}), 'sg-x'),
            'unrecorded attached gateway': (lambda c, r: c.r['igws'].append({'InternetGatewayId': 'igw-y', 'Tags': [],
                                                                             'Attachments': [{'VpcId': r['vpc']}]}), 'igw-y'),
            'network interface': (in_vpc('enis', {'NetworkInterfaceId': 'eni-x'}), 'eni-x'),
            'network ACL': (in_vpc('nacls', {'NetworkAclId': 'acl-x', 'IsDefault': False}), 'acl-x'),
            'VPC endpoint': (in_vpc('endpoints', {'VpcEndpointId': 'vpce-x'}), 'vpce-x'),
            'NAT gateway': (in_vpc('nats', {'NatGatewayId': 'nat-x', 'State': 'available'}), 'nat-x'),
            'egress-only gateway': (lambda c, r: c.r['eigws'].append({'EgressOnlyInternetGatewayId': 'eigw-x',
                                                                      'Attachments': [{'VpcId': r['vpc'], 'State': 'attached'}]}), 'eigw-x'),
            'virtual private gateway': (lambda c, r: c.r['vgws'].append({'VpnGatewayId': 'vgw-x',
                                                                         'VpcAttachments': [{'VpcId': r['vpc'], 'State': 'attached'}]}), 'vgw-x'),
            'peering as requester': (lambda c, r: c.r['peerings'].append({'VpcPeeringConnectionId': 'pcx-r', 'Status': {'Code': 'active'},
                                                                          'RequesterVpcInfo': {'VpcId': r['vpc']}, 'AccepterVpcInfo': {'VpcId': 'vpc-o'}}), 'pcx-r'),
            'peering as accepter': (lambda c, r: c.r['peerings'].append({'VpcPeeringConnectionId': 'pcx-a', 'Status': {'Code': 'pending-acceptance'},
                                                                         'RequesterVpcInfo': {'VpcId': 'vpc-o'}, 'AccepterVpcInfo': {'VpcId': r['vpc']}}), 'pcx-a'),
        }
        for name, (change, named) in cases.items():
            with self.subTest(name):
                self.refuses(change, named)

    def test_what_is_inert_or_ec2s_own_does_not_block(self):
        cloud = self.built()
        rec = self.rec()
        cloud.r['nats'].append({'NatGatewayId': 'nat-old', 'VpcId': rec['vpc'], 'State': 'deleted'})
        cloud.r['vgws'].append({'VpnGatewayId': 'vgw-old', 'VpcAttachments': [{'VpcId': rec['vpc'], 'State': 'detached'}]})
        cloud.r['peerings'].append({'VpcPeeringConnectionId': 'pcx-old', 'Status': {'Code': 'deleted'},
                                    'RequesterVpcInfo': {'VpcId': rec['vpc']}, 'AccepterVpcInfo': {'VpcId': 'vpc-o'}})
        self.assertEqual(burst.teardown_plan(self.cfg, cloud)[1], [])
        self.assertEqual(self.go(cloud), 0)

    def test_dispatch_by_program_name(self):
        for name, fn in (('frontier-vpc-setup', 'cmd_init'), ('frontier-vpc-teardown', 'cmd_teardown')):
            with mock.patch.object(burst.sys, 'argv', [f'/x/bin/{name}', '--dry-run']), \
                    mock.patch.object(burst, fn) as f:
                burst.main()
            self.assertTrue(f.call_args[0][1].dry_run)


class NoDefaultVpc(unittest.TestCase):
    def test_setup_dry_run_reports_it(self):
        aws = mock.Mock(side_effect=lambda *a: {'Vpcs': []} if a[1] == 'describe-vpcs' else {})
        with mock.patch.object(burst, 'die', side_effect=SystemExit(1)) as d:
            with self.assertRaises(SystemExit):
                burst.init_dry_run(CFG, aws, lambda k: '[]')
        self.assertIn('no default VPC', d.call_args[0][0])

    def test_default_vpc_without_a_gateway(self):
        def answer(*a):
            return {'describe-vpcs': {'Vpcs': [{'VpcId': 'vpc-d'}]},
                    'describe-subnets': {'Subnets': [{'AvailabilityZone': 'us-west-2a', 'SubnetId': 's'}]},
                    'describe-security-groups': {'SecurityGroups': [{'GroupId': 'sg'}]},
                    'describe-internet-gateways': {'InternetGateways': []},
                    'describe-route-tables': {'RouteTables': []}}[a[1]]
        with mock.patch.object(burst, 'die', side_effect=SystemExit(1)) as d:
            with self.assertRaises(SystemExit):
                burst.init_dry_run(CFG, mock.Mock(side_effect=answer), lambda k: '[]')
        self.assertIn('lacks an internet gateway', d.call_args[0][0])



class Mode(RunBase):
    def test_run_refuses_while_burst_mode_is_off(self):
        os.remove(burst.mode_path(self.cfg))
        aws = FakeAWS()
        self.assertEqual(self.go(aws), 1)
        self.assertEqual(aws.calls, [])
        self.assertEqual(self.led.events(), [])

    def test_on_records_who_and_when(self):
        os.remove(burst.mode_path(self.cfg))
        with mock.patch('builtins.print'), mock.patch.object(burst, 'install_reaper', return_value='loaded'):
            burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        rec = burst.burst_mode(self.cfg)
        self.assertEqual(rec['by'], 'julien')
        self.assertTrue(rec['at'])

    def test_run_sets_the_network_up_before_launching(self):
        aws = FakeAWS(run_ok=False)
        self.assertEqual(self.go(aws), 1)
        self.assertEqual(self.setups, [0])                     # before any AWS call
        self.assertIn(('ec2', 'run-instances'), aws.calls)

    def test_off_terminates_waits_then_tears_down(self):
        self.launched('i-1')
        order = []
        aws = FakeAWS(states={'i-1': 'running'})
        aws.terminate = lambda iids: order.append(('terminate', tuple(iids))) or aws.states.update({'i-1': 'shutting-down'}) or True
        polls = iter(['shutting-down', 'terminated'])
        aws.state_by_id = lambda iid: (next(polls, 'terminated'), None)
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-1', 'running')]), \
                mock.patch.object(burst, 'reconcile', lambda *a: order.append(('reconcile',)) or []), \
                mock.patch.object(burst, 'teardown', lambda cfg, a, dry, ending=(): order.append(('teardown', dry)) or 0), \
                mock.patch.object(burst, 'uninstall_reaper', lambda cfg: order.append(('uninstall',)) or 'removed'), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertEqual(cm.exception.code, 0)
        self.assertEqual(order, [('reconcile',), ('terminate', ('i-1',)), ('reconcile',), ('teardown', False),
                                 ('uninstall',)])
        self.assertIsNone(burst.burst_mode(self.cfg))

    def test_off_ends_only_the_instances_the_ledger_recorded_launching(self):
        self.launched('i-1')
        ended = []
        aws = FakeAWS(states={'i-1': 'running', 'i-other': 'running'})
        aws.terminate = lambda iids: ended.extend(iids) or aws.states.update({i: 'terminated' for i in iids}) or True
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-1', 'running'), ('i-other', 'running')]), \
                mock.patch.object(burst, 'reconcile', lambda *a: []), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: 1), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertEqual(ended, ['i-1'])
        self.assertEqual(cm.exception.code, 1)                 # teardown refuses while i-other lives
        self.assertTrue(any('left running' in str(c) and 'i-other' in str(c) for c in pr.call_args_list))

    def test_off_reconciles_first_so_an_unresolved_launch_is_ended(self):
        with self.led.locked():                                     # the launch's response was lost
            self.led.append(dict(entry('lost', start=burst.now()), event='intent'))
        ended = []
        aws = FakeAWS(states={'i-lost': 'running'}, tokens={'lost': ['i-lost']})
        aws.terminate = lambda iids: ended.extend(iids) or aws.states.update({i: 'terminated' for i in iids}) or True
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-lost', 'running')]), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: 0), \
                mock.patch.object(burst, 'uninstall_reaper', lambda cfg: 'removed'), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), mock.patch('builtins.print'):
            with self.assertRaises(SystemExit):
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertEqual(ended, ['i-lost'])

    def test_off_dry_run_reports_the_refusal_an_unlaunched_instance_causes(self):
        self.launched('i-1')
        net = FakeCloud(self.cfg)
        net.instances = [('i-1', 'running'), ('i-other', 'running')]
        with mock.patch.object(burst, 'AWS', lambda c: net), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=True))
        self.assertEqual(cm.exception.code, 1)
        refusals = [str(c) for c in burst.say.call_args_list if 'not terminated' in str(c)]
        self.assertTrue(refusals and 'i-other' in refusals[0] and 'i-1' not in refusals[0])

    def test_off_dry_run_counts_a_lost_launch_as_one_the_ledger_recorded(self):
        with self.led.locked():
            self.led.append(dict(entry('lost', start=burst.now()), event='intent'))
        net = FakeCloud(self.cfg)
        net.instances = [('i-lost', 'running')]
        net.find_by_token = lambda tok: [{'instance': 'i-lost'}] if tok == 'lost' else []
        with mock.patch.object(burst, 'AWS', lambda c: net), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=True))
        self.assertEqual(cm.exception.code, 0)
        self.assertTrue(any('would terminate: i-lost' in str(c) for c in pr.call_args_list))
        self.assertEqual([e['event'] for e in self.led.events()], ['intent'])     # the ledger is not written

    def test_off_stops_before_teardown_when_terminate_fails(self):
        self.launched('i-1')
        aws = FakeAWS(terminate_ok=(False,))
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-1', 'running')]), \
                mock.patch.object(burst, 'teardown', side_effect=AssertionError('no teardown')), \
                mock.patch.object(burst, 'uninstall_reaper', side_effect=AssertionError('the reaper stays')), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertEqual(cm.exception.code, 1)


class ReaperLifecycle(RunBase):
    """on installs the reaper, off uninstalls it; launchctl is stubbed and the LaunchAgents directory
    is a temporary one, so nothing is loaded on this machine."""

    def setUp(self):
        super().setUp()
        src = os.path.join(os.path.dirname(burst.__file__), 'ai.frontier-burst.reaper.plist')
        self.paths = ('lbl', src, os.path.join(self.d.name, 'LaunchAgents', 'lbl.plist'),
                      os.path.join(self.d.name, 'Logs'))
        self.runs, self.loaded, self.bootstrap_rc = [], False, 0

        def fake_run(cmd, **kw):
            self.runs.append((cmd[1], os.path.exists(self.paths[2])))
            if cmd[1] == 'print':
                return mock.Mock(returncode=0 if self.loaded else 1)
            if cmd[1] == 'bootstrap':
                self.loaded = self.bootstrap_rc == 0
                return mock.Mock(returncode=self.bootstrap_rc, stderr='boom')
            self.loaded = False
            return mock.Mock(returncode=0, stderr='')
        for p in (mock.patch.object(burst, 'reaper_paths', return_value=self.paths),
                  mock.patch.object(burst.subprocess, 'run', side_effect=fake_run),
                  mock.patch('builtins.print')):
            p.start()
            self.patches.append(p)
        os.remove(burst.mode_path(self.cfg))

    def test_on_installs_the_reaper(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertTrue(self.loaded)
        self.assertTrue(os.path.isfile(self.paths[2]))
        self.assertIsNotNone(burst.burst_mode(self.cfg))

    def test_on_leaves_burst_mode_off_when_the_reaper_will_not_load(self):
        self.bootstrap_rc = 5
        with self.assertRaises(SystemExit):
            burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertIsNone(burst.burst_mode(self.cfg))

    def test_uninstall_removes_the_plist_before_the_bootout(self):
        burst.install_reaper(self.cfg)
        self.runs.clear()
        burst.uninstall_reaper(self.cfg)
        self.assertFalse(self.loaded)
        self.assertIn(('bootout', False), self.runs)

    def off(self, teardown_rc=0, terminate_ok=True):
        if 'i-1' not in burst.recorded_instances(self.led.entries()):
            self.launched('i-1')
        aws = FakeAWS(states={'i-1': 'running'}, terminate_ok=(terminate_ok,))
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-1', 'running')]), \
                mock.patch.object(burst, 'wait_terminated', lambda a, i: []), \
                mock.patch.object(burst, 'reconcile', lambda *a: []), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: teardown_rc):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        return cm.exception.code

    def test_off_that_completes_clears_the_marker_and_uninstalls_the_reaper(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertEqual(self.off(), 0)
        self.assertIsNone(burst.off_pending(self.cfg))
        self.assertFalse(self.loaded)
        self.assertFalse(os.path.exists(self.paths[2]))
        self.assertIsNone(burst.burst_mode(self.cfg))

    def test_off_whose_teardown_is_refused_keeps_the_marker_and_the_reaper(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertEqual(self.off(teardown_rc=1), 1)
        self.assertIsNotNone(burst.off_pending(self.cfg))
        self.assertTrue(self.loaded)
        self.assertIsNone(burst.burst_mode(self.cfg))

    def test_off_that_cannot_terminate_keeps_the_marker_and_the_reaper(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertEqual(self.off(terminate_ok=False), 1)
        self.assertIsNotNone(burst.off_pending(self.cfg))
        self.assertTrue(self.loaded)

    def test_reap_reruns_an_unfinished_off(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.off(teardown_rc=1)
        offs = []
        with mock.patch.object(burst, 'AWS', lambda c: FakeAWS(live=[])), \
                mock.patch.object(burst, 'cmd_off', lambda cfg, o: offs.append(o.dry_run)):
            with self.assertRaises(SystemExit):
                burst.cmd_reap(self.cfg, mock.Mock(all=False, dry_run=False))
        self.assertEqual(offs, [False])

    def test_on_supersedes_an_unfinished_off(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.off(teardown_rc=1)
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertIsNone(burst.off_pending(self.cfg))

    def test_off_dry_run_leaves_the_reaper(self):
        burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        with mock.patch.object(burst, 'AWS', lambda c: FakeAWS()), \
                mock.patch.object(burst, 'not_terminated', lambda a: []), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: 0):
            with self.assertRaises(SystemExit):
                burst.cmd_off(self.cfg, mock.Mock(dry_run=True))
        self.assertTrue(self.loaded)
        self.assertIsNotNone(burst.burst_mode(self.cfg))


def lock_held(cfg):
    """Whether another holder has <stateDir>/mode.lock."""
    import fcntl
    with open(os.path.join(cfg['stateDir'], 'mode.lock'), 'w') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(f, fcntl.LOCK_UN)
        return False


class StateLocking(RunBase):
    """on, off and run's check-to-launch sequence share one lock, so the run/off, on/off and
    two-first-runs races can't interleave."""

    def test_run_checks_burst_mode_after_taking_the_lock(self):
        real = burst.StateLock.acquire

        def acquire_after_an_off(lock):       # an off finished while this run waited for the lock
            real(lock)
            os.remove(burst.mode_path(self.cfg))
        aws = FakeAWS()
        with mock.patch.object(burst.StateLock, 'acquire', acquire_after_an_off):
            self.assertEqual(self.go(aws), 1)
        self.assertEqual(aws.calls, [])
        self.assertFalse(lock_held(self.cfg))

    def test_network_setup_and_launch_run_under_the_lock(self):
        seen = {}
        aws = FakeAWS(run_ok=False)
        aws.on_run = lambda args: seen.setdefault('launch', lock_held(self.cfg))
        with mock.patch.object(burst, 'setup_network',
                               lambda cfg, a: seen.setdefault('setup', lock_held(self.cfg)) and 'ready'):
            self.assertEqual(self.go(aws), 1)
        self.assertEqual(seen, {'setup': True, 'launch': True})
        self.assertFalse(lock_held(self.cfg))

    def test_the_lock_is_released_once_the_instance_is_launched(self):
        seen = {}

        class AfterLaunch(FakeAWS):
            def __call__(inner, *a):
                if a[:2] == ('ec2', 'wait'):
                    seen['after'] = lock_held(self.cfg)
                    raise RuntimeError('stop the test here')
                return FakeAWS.__call__(inner, *a)
        aws = AfterLaunch(states={'i-new': 'running'})
        self.assertEqual(self.go(aws), 1)
        self.assertEqual(seen, {'after': False})

    def test_off_and_on_hold_the_lock(self):
        seen = []
        with mock.patch.object(burst, 'AWS', lambda c: FakeAWS()), \
                mock.patch.object(burst, 'not_terminated', lambda a: []), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: seen.append(('off', lock_held(self.cfg))) or 0), \
                mock.patch.object(burst, 'uninstall_reaper', lambda cfg: 'removed'), \
                mock.patch.object(burst, 'install_reaper', lambda cfg: seen.append(('on', lock_held(self.cfg))) or 'loaded'), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit):
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
            burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertEqual(seen, [('off', True), ('on', True)])
        self.assertFalse(lock_held(self.cfg))


class ReaperPass(RunBase):
    def reap(self, env, aws):
        with mock.patch.dict(os.environ, env), mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch('builtins.print'), mock.patch.object(burst, 'die', side_effect=self.fake_die):
            with self.assertRaises(SystemExit):
                burst.cmd_reap(self.cfg, mock.Mock(all=False, dry_run=False))

    @staticmethod
    def fake_die(msg, code=2):
        burst.LAST_ERROR[:] = [msg]
        raise SystemExit(code)

    def test_a_reaper_pass_records_ok(self):
        self.reap({'FRONTIER_BURST_REAPER': '1'}, FakeAWS(live=[]))
        p = burst.last_pass(self.cfg)
        self.assertEqual(p['outcome'], 'ok')
        self.assertNotIn('PROBLEM', burst.pass_line(self.cfg, burst.now(), True))

    def test_a_failed_pass_records_the_error(self):
        aws = FakeAWS(live=[])
        aws.check_account = lambda: burst.die('wrong account', 1)
        self.reap({'FRONTIER_BURST_REAPER': '1'}, aws)
        self.assertEqual(burst.last_pass(self.cfg)['outcome'], 'failed: wrong account')
        self.assertIn('PROBLEM', burst.pass_line(self.cfg, burst.now(), True))

    def test_a_manual_reap_records_nothing(self):
        with mock.patch.dict(os.environ, {'FRONTIER_BURST_REAPER': ''}):
            self.reap({}, FakeAWS(live=[]))
        self.assertIsNone(burst.last_pass(self.cfg))

    def test_a_missing_pass_is_a_problem_only_while_needed(self):
        self.assertIn('PROBLEM', burst.pass_line(self.cfg, burst.now(), True))
        self.assertNotIn('PROBLEM', burst.pass_line(self.cfg, burst.now(), False))
        self.reap({'FRONTIER_BURST_REAPER': '1'}, FakeAWS(live=[]))
        self.assertIn('PROBLEM', burst.pass_line(self.cfg, burst.now() + dt.timedelta(minutes=31), True))


class ResultsPath(RunBase):
    def test_a_results_path_that_names_a_file_is_refused_before_any_aws_call(self):
        aws = FakeAWS()
        self.assertEqual(self.go(aws, results='out/summary.json'), 2)
        self.assertEqual(aws.calls, [])
        self.assertFalse(lock_held(self.cfg))

    def test_a_directory_is_accepted(self):
        aws = FakeAWS(run_ok=False)
        self.assertEqual(self.go(aws, results='out:/tmp/x'), 1)            # got as far as the launch
        self.assertIn(('ec2', 'run-instances'), aws.calls)


class StatusCostTags(RunBase):
    def test_an_instance_missing_a_cost_tag_is_labelled_and_counted_as_unknown(self):
        aws = FakeAWS(live=[live('i-y', price=None), live('i-z', deadline=None), live('i-ok')])
        aws.check_account = lambda: None
        with mock.patch.object(burst, 'AWS', lambda c: aws), mock.patch.object(burst, 'reaper_loaded', lambda c: False), \
                mock.patch.object(burst, 'teardown_plan', lambda c, a: ([], [])), \
                mock.patch('builtins.print') as pr:
            burst.cmd_status(self.cfg, mock.Mock())
        out = [str(c) for c in pr.call_args_list]
        self.assertTrue(any('i-y' in o and 'WITHOUT COST TAGS' in o for o in out))
        self.assertTrue(any('i-z' in o and 'WITHOUT COST TAGS' in o for o in out))
        self.assertFalse(any('i-ok' in o and 'WITHOUT COST TAGS' in o for o in out))
        self.assertTrue(any('unknown cost of 2 instances WITHOUT COST TAGS' in o for o in out))


class NetworkWhileOff(RunBase):
    """With burst mode off, `off` still leaves no burst network, and `status` names one that exists."""

    def built(self):
        cloud = FakeCloud(self.cfg)
        burst.init_network(self.cfg, cloud, '203.0.113.7', lambda rec: burst.save_record(self.cfg, rec))
        return cloud

    def status(self, cloud):
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch.object(burst, 'reaper_loaded', lambda c: False), \
                mock.patch('builtins.print') as pr:
            burst.cmd_status(self.cfg, mock.Mock())
        return [str(c) for c in pr.call_args_list]

    def test_status_flags_a_network_left_while_burst_mode_is_off(self):
        os.remove(burst.mode_path(self.cfg))
        cloud = self.built()
        out = self.status(cloud)
        vpc = burst.load_record(self.cfg)['vpc']
        self.assertTrue(any(f'burst network: PROBLEM, left while burst mode is off: {vpc}' in o for o in out))

    def test_status_names_what_off_cannot_delete(self):
        os.remove(burst.mode_path(self.cfg))
        cloud = self.built()
        cloud.r['enis'].append({'NetworkInterfaceId': 'eni-x', 'VpcId': burst.load_record(self.cfg)['vpc']})
        self.assertTrue(any("can't delete it until" in o and 'eni-x' in o for o in self.status(cloud)))

    def test_status_names_a_tagged_network_no_record_names(self):
        cloud = self.built()
        vpc = burst.load_record(self.cfg)['vpc']
        os.remove(burst.record_path(self.cfg))
        self.assertTrue(any('PROBLEM' in o and f'VPC {vpc} is not in the identity record' in o for o in self.status(cloud)))

    def test_status_names_a_lapsed_sign_in_and_still_shows_the_reapers_failed_pass(self):
        burst.LAST_ERROR[:] = []
        with open(burst.pass_path(self.cfg), 'w') as f:
            json.dump({'at': burst.ts(burst.now()), 'outcome': 'failed: Error when retrieving token from sso'}, f)
        cloud = FakeCloud(self.cfg)
        cloud.check_account = lambda: (_ for _ in ()).throw(RuntimeError('aws sts get-caller-identity failed: token expired'))
        cloud.live_instances = lambda: self.fail('no AWS read after a failed sign-in')
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_status(self.cfg, mock.Mock())
        out = [str(c) for c in pr.call_args_list]
        self.assertEqual(cm.exception.code, 1)
        self.assertIn('AWS: PROBLEM, aws sts get-caller-identity failed: token expired. Instances', out[0])
        self.assertIn('aws sso login --profile experiments-legacy', out[0])
        self.assertTrue(any('from the ledger alone' in o for o in out))
        self.assertTrue(any('reaper last pass: PROBLEM' in o and 'token' in o for o in out))

    def test_status_names_aws_sso_login_for_a_sign_in_never_made(self):
        cloud = FakeCloud(self.cfg)
        cloud.check_account = lambda: (_ for _ in ()).throw(RuntimeError('aws sts get-caller-identity failed: Error '
                                                                          'loading SSO Token: Token for julien does not exist'))
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit):
                burst.cmd_status(self.cfg, mock.Mock())
        self.assertIn('aws sso login --profile experiments-legacy', str(pr.call_args_list[0]))

    def test_status_names_aws_sso_login_only_for_a_sign_in_problem(self):
        cloud = FakeCloud(self.cfg)
        cloud.check_account = lambda: (_ for _ in ()).throw(RuntimeError('aws sts get-caller-identity failed: '
                                                                          'Could not connect to the endpoint URL'))
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            with self.assertRaises(SystemExit):
                burst.cmd_status(self.cfg, mock.Mock())
        first = str(pr.call_args_list[0])
        self.assertIn('Could not connect to the endpoint URL', first)
        self.assertNotIn('aws sso login', first)

    def test_status_does_not_mark_a_lost_launchs_instance_as_left_running(self):
        with self.led.locked():
            self.led.append(dict(entry('lost', start=burst.now()), event='intent'))
        cloud = FakeCloud(self.cfg)
        cloud.live_instances = lambda: [live('i-lost'), live('i-other')]
        cloud.find_by_token = lambda tok: [{'instance': 'i-lost'}] if tok == 'lost' else []
        out = self.status(cloud)
        self.assertFalse(any('i-lost' in o and 'leaves it running' in o for o in out))
        self.assertTrue(any('i-other' in o and 'leaves it running' in o for o in out))
        self.assertEqual([e['event'] for e in self.led.events()], ['intent'])     # status writes nothing

    def test_status_reports_no_network(self):
        self.assertTrue(any('burst network: none' in o for o in self.status(FakeCloud(self.cfg))))

    def test_status_lists_the_installs_and_the_unused_approvals(self):
        out = self.status(FakeCloud(self.cfg))
        self.assertTrue(any('installs: approved (test,' in o and burst.NFT_INSTALL in o and CFG['bootstrap'] in o
                            for o in out))

    def test_off_with_burst_mode_already_off_tears_the_network_down(self):
        os.remove(burst.mode_path(self.cfg))
        cloud = self.built()
        installs = []
        with mock.patch.object(burst, 'AWS', lambda c: cloud), mock.patch.object(burst, 'reaper_loaded', lambda c: False), \
                mock.patch.object(burst, 'install_reaper', lambda cfg: installs.append(1) or 'loaded'), \
                mock.patch.object(burst, 'uninstall_reaper', lambda cfg: 'removed'), mock.patch('builtins.print'):
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertEqual(cm.exception.code, 0)
        self.assertEqual(installs, [1])      # loaded first, so an unfinished teardown is rerun
        self.assertEqual(cloud.r['vpcs'], [])
        self.assertIsNone(burst.load_record(self.cfg))
        self.assertIsNone(burst.off_pending(self.cfg))


class Installs(RunBase):
    """Burst mode approves launches; each run's installs wait for the user's own approval."""

    def test_run_refuses_without_an_approval_before_any_aws_call(self):
        os.remove(burst.approvals_path(self.cfg))
        aws = FakeAWS()
        with mock.patch('sys.stderr', new_callable=io.StringIO) as err:
            self.assertEqual(self.go(aws), 1)
        self.assertEqual(aws.calls, [])
        self.assertIn(burst.NFT_INSTALL, err.getvalue())
        self.assertIn(CFG['bootstrap'], err.getvalue())
        self.assertFalse(lock_held(self.cfg))

    def test_an_approval_of_other_commands_does_not_count(self):
        os.remove(burst.approvals_path(self.cfg))
        self.approve(installs=[burst.NFT_INSTALL, 'sudo dnf install -y -q gcc'])
        aws = FakeAWS()
        with mock.patch('sys.stderr', new_callable=io.StringIO):
            self.assertEqual(self.go(aws), 1)
        self.assertEqual(aws.calls, [])

    def test_one_approval_covers_every_run(self):
        aws = FakeAWS(states={'i-new': 'running'})
        with mock.patch.object(burst, 'Box', side_effect=RuntimeError('stop here')), \
                mock.patch.object(FakeAWS, '__call__', lambda s, *a: {} if a[:2] == ('ec2', 'wait') else {}), \
                mock.patch.object(FakeAWS, 'describe', lambda s, iid: {'PublicIpAddress': '198.51.100.1'}, create=True):
            self.assertEqual(self.go(aws), 1)
        self.assertIn(('ec2', 'run-instances'), aws.calls)
        self.assertIsNotNone(burst.approval_for(self.cfg))                  # a launch leaves the approval in place
        aws = FakeAWS(run_ok=False)
        self.assertEqual(self.go(aws), 1)                                   # so the next run reaches its launch too
        self.assertIn(('ec2', 'run-instances'), aws.calls)

    def test_changed_commands_make_run_refuse_again(self):
        self.assertEqual(self.go(FakeAWS(run_ok=False)), 1)                 # approved: the run reaches its launch
        cfg = dict(self.cfg, bootstrap=self.cfg['bootstrap'] + ' && sudo dnf install -y -q gcc')
        aws = FakeAWS()
        with mock.patch.object(burst, 'AWS', lambda c: aws), mock.patch('sys.stderr', new_callable=io.StringIO) as err:
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_run(cfg, self.opts())
        self.assertEqual(cm.exception.code, 1)
        self.assertEqual(aws.calls, [])
        self.assertIn('changed since the user last approved', err.getvalue())
        self.assertIn('sudo dnf install -y -q gcc', err.getvalue())
        with mock.patch.object(burst, 'AWS', lambda c: FakeCloud(cfg)), mock.patch.object(burst, 'reaper_loaded', lambda c: False), \
                mock.patch('builtins.print') as pr:
            burst.cmd_status(cfg, mock.Mock())
        self.assertTrue(any('installs: changed since the user approved them' in str(c) for c in pr.call_args_list))

    def test_the_job_runs_in_the_job_users_virtualenv(self):
        box = mock.Mock(job='/home/burst/job', cfg=self.cfg)
        burst.start_job(box, None, 'true')
        cmd = box.run.call_args_list[-1][0][0]
        self.assertIn('--setenv=VIRTUAL_ENV=/home/burst/.venv', cmd)
        self.assertIn('--setenv=PATH=/home/burst/.venv/bin:', cmd)
        self.assertIn('-m venv /home/burst/.venv', CFG['bootstrap'])
        self.assertNotIn('--user', CFG['bootstrap'])


    def test_approve_installs_records_the_exact_commands(self):
        os.remove(burst.approvals_path(self.cfg))
        with mock.patch('builtins.print'):
            burst.cmd_approve_installs(self.cfg, mock.Mock(by='julien'))
        a = burst.install_approval(self.cfg)
        self.assertEqual((a['by'], a['installs']), ('julien', [burst.NFT_INSTALL, CFG['bootstrap']]))
        self.assertIsNotNone(burst.approval_for(self.cfg))

    def test_turning_burst_mode_on_approves_no_install(self):
        os.remove(burst.approvals_path(self.cfg))
        with mock.patch('builtins.print'), mock.patch.object(burst, 'install_reaper', return_value='loaded'):
            burst.cmd_on(self.cfg, mock.Mock(by='julien'))
        self.assertIsNone(burst.approval_for(self.cfg))

    def test_a_dry_run_without_an_approval_would_refuse(self):
        os.remove(burst.approvals_path(self.cfg))
        aws = FakeAWS()
        aws.call = lambda *a, dry=False: burst.Res(True, None, 'DryRunOperation')
        self.assertEqual(self.go(aws, dry_run=True), 1)


class LoginKey(RunBase):
    def test_each_run_logs_in_with_a_key_of_its_own(self):
        seen = {}

        class Launches(FakeAWS):
            def __call__(inner, *a):
                return {} if a[:2] == ('ec2', 'wait') else FakeAWS.__call__(inner, *a)

            def describe(inner, iid):
                return {'PublicIpAddress': '198.51.100.1'}

        def run(args):
            seen['udata'] = args[args.index('--user-data') + 1]
            seen['args'] = args

        def box(cfg, host, kh, key):
            with open(key + '.pub') as f:
                seen['pub'] = f.read().strip()
            raise RuntimeError('stop here')
        aws = Launches(states={'i-new': 'running'})
        aws.on_run = run
        with mock.patch.object(burst, 'Box', side_effect=box):
            self.assertEqual(self.go(aws), 1)
        self.assertNotIn('--key-name', seen['args'])
        self.assertIn(f'ssh_authorized_keys:\n  - {seen["pub"]}\n', seen['udata'])


class DryRunSetupRefusal(RunBase):
    def test_both_dry_runs_report_a_setup_that_would_refuse(self):
        tagged = [{'VpcId': 'vpc-x', 'Tags': [{'Key': k, 'Value': v} for k, v in CFG['tags'].items()]}]

        class Tagged(FakeAWS):
            def __call__(inner, *a):
                return {'Vpcs': tagged} if a[:2] == ('ec2', 'describe-vpcs') else FakeAWS.__call__(inner, *a)
        aws = Tagged()
        aws.call = lambda *a, dry=False: burst.Res(True, None, 'DryRunOperation')
        self.assertEqual(self.go(aws, dry_run=True), 1)
        self.assertTrue(any('would refuse' in str(c) and 'vpc-x' in str(c) for c in burst.say.call_args_list))
        with mock.patch.object(burst, 'AWS', lambda c: Tagged()), \
                mock.patch.object(burst, 'init_dry_run', side_effect=AssertionError('no stand-in')), \
                mock.patch('sys.stderr', new_callable=io.StringIO) as err:
            with self.assertRaises(SystemExit) as cm:
                burst.cmd_init(self.cfg, mock.Mock(dry_run=True))
        self.assertEqual(cm.exception.code, 1)
        self.assertIn('vpc-x', err.getvalue())

class Account(unittest.TestCase):
    def test_every_aws_call_names_the_profile_and_the_account_is_checked(self):
        cfg = dict(CFG, account='430067032494', profile='experiments-legacy')
        seen = []

        def fake_run(cmd, **kw):
            seen.append(cmd)
            return mock.Mock(returncode=0, stdout='{"Account": "257498453293"}', stderr='')
        with mock.patch.object(burst.subprocess, 'run', side_effect=fake_run), \
                mock.patch.object(burst, 'die', side_effect=SystemExit(2)) as d:
            with self.assertRaises(SystemExit):
                burst.AWS(cfg).check_account()
        self.assertEqual(seen[0][:3], ['aws', '--profile', 'experiments-legacy'])
        self.assertIn('257498453293', d.call_args[0][0])


class Expiry(RunBase):
    def mode_at(self, t):
        with open(burst.mode_path(self.cfg), 'w') as f:
            json.dump({'by': 'test', 'at': burst.ts(t)}, f)
        return burst.burst_mode(self.cfg)

    def closed(self, lid, start, end):
        with self.led.locked():
            self.led.append(dict(entry(lid, start=start), event='intent'))
            self.led.append({'event': 'launched', 'id': lid, 'instance': 'i-' + lid})
            self.led.append({'event': 'closed', 'id': lid, 'end': burst.ts(end)})

    def test_default_is_12_hours(self):
        self.assertEqual(CFG['idleExpiryHours'], 12)

    def test_expires_idle_hours_after_activation(self):
        self.assertEqual(burst.mode_expiry(self.cfg, self.mode_at(at(8)), {}), at(20))

    def test_a_run_moves_the_expiry(self):
        self.closed('a', at(10), at(11))
        self.assertEqual(burst.mode_expiry(self.cfg, self.mode_at(at(8)), self.led.entries()), at(23))

    def test_an_open_run_never_expires(self):
        with self.led.locked():
            self.led.append(dict(entry('a', start=at(10)), event='intent'))
        self.assertIsNone(burst.mode_expiry(self.cfg, self.mode_at(at(8)), self.led.entries()))

    def test_run_refuses_once_expired_before_any_aws_call(self):
        self.mode_at(burst.now() - dt.timedelta(hours=13))
        aws = FakeAWS()
        self.assertEqual(self.go(aws), 1)
        self.assertEqual(aws.calls, [])

    def reap(self, dry=False):
        offs = []
        with mock.patch.object(burst, 'AWS', lambda c: FakeAWS(live=[])), \
                mock.patch.object(burst, 'cmd_off', lambda cfg, o: offs.append(o.dry_run)), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit):
                burst.cmd_reap(self.cfg, mock.Mock(all=False, dry_run=dry))
        return offs

    def test_reap_runs_off_once_expired(self):
        self.mode_at(burst.now() - dt.timedelta(hours=13))
        self.assertEqual(self.reap(), [False])

    def test_reap_leaves_burst_mode_on_before_the_expiry(self):
        self.mode_at(burst.now() - dt.timedelta(hours=11))
        self.assertEqual(self.reap(), [])

    def test_reap_dry_run_only_reports_the_expiry(self):
        self.mode_at(burst.now() - dt.timedelta(hours=13))
        self.assertEqual(self.reap(dry=True), [])

    def test_status_shows_the_expiry(self):
        m = self.mode_at(at(8))
        self.assertIn('expires 2026-10-24 20:00Z', burst.expiry_line(self.cfg, m, {}, at(9)))
        self.assertIn('EXPIRED', burst.expiry_line(self.cfg, m, {}, at(21)))


class SmallTasks(RunBase):
    def finished(self, lid, start, end, job):
        with self.led.locked():
            self.led.append(dict(entry(lid, start=start), event='intent'))
            self.led.append({'event': 'launched', 'id': lid, 'instance': 'i-' + lid})
            self.led.append({'event': 'job', 'id': lid, 'exit': 0, 'seconds': job})
            self.led.append({'event': 'closed', 'id': lid, 'end': burst.ts(end)})

    def test_seed_when_no_run_finished(self):
        self.assertEqual(burst.overhead_median(self.cfg, {}), (66.0, 0))
        self.assertAlmostEqual(burst.min_worthwhile_minutes(self.cfg, {}), 3 * 66 / 60)

    def test_median_from_the_ledger(self):
        self.finished('a', at(18, 27), at(18, 28, ) + dt.timedelta(seconds=13), 6)   # run 1: 73 - 6 = 67 s
        self.finished('b', at(19), at(19, 3), 60)                                  # 180 - 60 = 120 s
        self.finished('c', at(20), at(20, 2), 30)                                  # 120 - 30 = 90 s
        self.assertEqual(burst.overhead_median(self.cfg, self.led.entries()), (90.0, 3))

    def test_the_jobs_own_setup_counts_against_it(self):
        self.assertAlmostEqual(burst.min_worthwhile_minutes(self.cfg, {}, 10.0), 3 * (66 / 60 + 10))
        aws = FakeAWS()
        self.assertEqual(self.go(aws, est_minutes=20.0, est_setup_minutes=10.0), 1)   # under 3 x 11.1
        self.assertEqual(aws.calls, [])
        aws = FakeAWS(run_ok=False)
        self.assertEqual(self.go(aws, est_minutes=40.0, est_setup_minutes=10.0), 1)   # passes, then the launch fails
        self.assertIn(('ec2', 'run-instances'), aws.calls)

    def test_default_hours(self):
        self.assertEqual(burst.default_hours(self.cfg, {}, 20.0, 5.0), 1.0)        # 46.1 min -> 1 h
        self.assertEqual(burst.default_hours(self.cfg, {}, 90.0, 10.0), 4.0)       # 191.1 min -> 4 h
        self.assertEqual(burst.default_hours(self.cfg, {}, 600.0, 0.0), self.cfg['maxHours'])

    def test_run_without_hours_takes_the_default(self):
        aws = FakeAWS(run_ok=False)
        self.go(aws, hours=None, est_minutes=90.0, est_setup_minutes=10.0)
        intent = [e for e in self.led.events() if e['event'] == 'intent'][0]
        self.assertEqual(intent['hours'], 4.0)

    def test_the_ledger_records_kind_and_the_start_of_the_command(self):
        aws = FakeAWS(run_ok=False)
        self.go(aws, kind='strizh bench sweep', cmd='x' * 300)
        e = list(self.led.entries().values())[0]
        self.assertEqual((e['kind'], e['cmd']), ('strizh bench sweep', 'x' * 200))

    def test_ledger_all_shows_runs_older_than_24_hours(self):
        self.finished('old', at(1, day=20), at(2, day=20), 60)
        for every, shown in ((False, False), (True, True)):
            with mock.patch('builtins.print') as pr:
                burst.cmd_ledger(self.cfg, mock.Mock(all=every))
            self.assertEqual(any('i-old' in str(c) for c in pr.call_args_list), shown)

    def test_refuses_a_small_job_before_any_aws_call(self):
        aws = FakeAWS()
        self.assertEqual(self.go(aws, est_minutes=3.0), 1)          # under 3 x 66 s = 3.3 min
        self.assertEqual(aws.calls, [])
        self.assertEqual(self.setups, [])

    def test_records_timing_and_warns_when_the_job_was_shorter_than_overhead(self):
        self.finished('a', at(18, 27), at(18, 28) + dt.timedelta(seconds=13), 6)
        burst.record_timing(self.led, 'a', 4.0)
        e = self.led.entries()['a']
        self.assertEqual(e['overheadSeconds'], 67)
        self.assertEqual(e['estMinutes'], 4.0)
        self.assertTrue(any('WARNING' in str(c) for c in burst.say.call_args_list))


class Remote:
    """Stands in for Box: records each remote script, and every one succeeds."""
    last = None

    def __init__(self, cfg, host, kh, key):
        self.cfg, self.host, self.key, self.job = cfg, host, key, '/home/burst/job'
        self.scripts = []
        Remote.last = self

    def run(self, script, stdin=None, capture=False, check=True):
        self.scripts.append(script)
        return mock.Mock(returncode=0, stdout=b'')

    def as_job(self, script):
        return f'AS-JOB {script}'


class Running(FakeAWS):
    """A FakeAWS whose launched instance comes up and stays running."""

    def __call__(self, *a):
        if a[:2] == ('ec2', 'wait'):
            self.calls.append(a[:2])
            self.states['i-new'] = 'running'
            return {}
        return FakeAWS.__call__(self, *a)

    def describe(self, iid):
        return {'PublicIpAddress': '198.51.100.1'}


class KeptBase(RunBase):
    """Whole runs, launch to end, with the remote side stubbed: the job's outcome is poll_job's."""

    def setUp(self):
        super().setUp()
        self.uploads = []
        for p in (mock.patch.object(burst, 'Box', Remote), mock.patch.object(burst, 'wait_ssh', lambda b, d: None),
                  mock.patch.object(burst, 'start_job', lambda b, s, c: None),
                  mock.patch.object(burst, 'upload', lambda b, local, dest, files: self.uploads.append(dest))):
            p.start()
            self.patches.append(p)

    def opts(self, **kw):
        return super().opts(**dict({'hours': None}, **kw))      # 2M + S + overhead: 3 h, room for a restart's 2 h

    def job(self, aws, outcome=(3, 60), **kw):
        """A run whose job ends with outcome: (exit, seconds), an exception it raises, or a function
        that stands in for poll_job."""
        poll = mock.Mock(return_value=outcome) if isinstance(outcome, tuple) else mock.Mock(side_effect=outcome)
        with mock.patch.object(burst, 'poll_job', poll), mock.patch.object(burst, 'fetch_results'):
            return self.go(aws, **kw)

    def events(self, kind):
        return [e for e in self.led.events() if e['event'] == kind]


class DeadlineSchedule(KeptBase):
    """312: AWS terminates each instance at its deadline, whatever happens to its OS or this Mac."""

    def test_launch_creates_a_schedule_that_terminates_that_instance_at_its_deadline(self):
        aws = Running()
        self.assertEqual(self.job(aws, (0, 60)), 0)
        intent = self.events('intent')[0]
        args = aws.calls.index(('scheduler', 'create-schedule'))
        self.assertLess(args, aws.calls.index(('ec2', 'wait')))           # in place before the instance runs
        self.assertEqual(self.events('scheduled')[0]['name'], 'frontier-burst-i-new')
        a = aws.created[0]                                                  # what `run` sent
        self.assertEqual((a[a.index('--name') + 1], a[a.index('--group-name') + 1]),
                         ('frontier-burst-i-new', 'frontier-burst'))
        target = json.loads(a[a.index('--target') + 1])
        self.assertEqual(target['Arn'], 'arn:aws:scheduler:::aws-sdk:ec2:terminateInstances')
        self.assertEqual(json.loads(target['Input']), {'InstanceIds': ['i-new']})
        self.assertEqual(target['RoleArn'], CFG['schedulerRole'])
        expr = a[a.index('--schedule-expression') + 1]
        self.assertEqual(burst.parse_time(expr[3:-1]), burst.parse_time(intent['deadline']))
        self.assertEqual(a[a.index('--schedule-expression-timezone') + 1], 'UTC')
        self.assertEqual(a[a.index('--action-after-completion') + 1], 'DELETE')
        self.assertEqual(json.loads(a[a.index('--flexible-time-window') + 1]), {'Mode': 'OFF'})

    def test_the_schedule_is_in_utc_whatever_the_deadlines_zone(self):
        pacific = dt.timezone(dt.timedelta(hours=-8))
        a = burst.schedule_args(CFG, 'i-1', dt.datetime(2026, 10, 24, 4, 0, tzinfo=pacific))
        self.assertEqual(a[a.index('--schedule-expression') + 1], 'at(2026-10-24T12:00:00)')

    def test_an_instance_without_a_schedule_is_ended_and_the_run_fails(self):
        aws = Running(schedule_err='An error occurred (ValidationException): the execution role cannot be assumed')
        self.assertEqual(self.job(aws, (0, 60)), 1)
        self.assertEqual(aws.calls.count(('scheduler', 'create-schedule')), 3)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertNotIn(('ec2', 'wait'), aws.calls)
        self.assertEqual(self.events('parked'), [])
        self.assertTrue(any('frontier-burst-scheduler' in str(c) for c in burst.say.call_args_list))

    def test_an_existing_schedule_counts(self):
        aws = FakeAWS(schedule_err='An error occurred (ConflictException): schedule already exists')
        burst.schedule_end(self.cfg, aws, self.led, 'a', 'i-1', at(14))
        self.assertEqual(aws.calls.count(('scheduler', 'create-schedule')), 1)
        self.assertEqual(self.events('scheduled')[0]['name'], 'frontier-burst-i-1')

    def test_closing_an_entry_deletes_its_schedule_on_every_path(self):
        for how in ('terminate', 'reconcile'):
            with self.subTest(how=how):
                lid = 'e-' + how
                self.launched('i-' + how, lid)
                with self.led.locked():
                    self.led.append({'event': 'scheduled', 'id': lid, 'name': 'frontier-burst-i-' + how})
                aws = FakeAWS(states={'i-' + how: 'running' if how == 'terminate' else 'terminated'})
                if how == 'terminate':
                    burst.terminate_and_close(self.cfg, aws, self.led, ['i-' + how])
                else:
                    with self.led.locked():
                        burst.reconcile(self.cfg, aws, self.led, burst.now())
                self.assertTrue(self.led.entries()[lid].get('end'))
                self.assertIn(('scheduler', 'delete-schedule'), aws.calls)

    def test_a_reconcile_schedules_an_instance_left_without_one(self):
        self.launched('i-1', 'a')                                           # run died before scheduling it
        with self.led.locked():
            self.led.append(dict(entry('lost', start=burst.now()), event='intent'))   # response lost
        aws = FakeAWS(states={'i-1': 'running', 'i-lost': 'pending'}, tokens={'lost': ['i-lost']})
        with self.led.locked():
            burst.reconcile(self.cfg, aws, self.led, burst.now())
        sent = {a[a.index('--name') + 1]: json.loads(json.loads(a[a.index('--target') + 1])['Input'])
                for a in aws.created}
        self.assertEqual(sent, {'frontier-burst-i-1': {'InstanceIds': ['i-1']},
                                'frontier-burst-i-lost': {'InstanceIds': ['i-lost']}})
        self.assertEqual(sorted(e['id'] for e in self.events('scheduled')), ['a', 'lost'])
        with self.led.locked():                                             # once is enough
            burst.reconcile(self.cfg, aws, self.led, burst.now())
        self.assertEqual(len(aws.created), 2)

    def test_a_reconcile_that_cannot_schedule_goes_on(self):
        self.launched('i-1', 'a')
        aws = FakeAWS(states={'i-1': 'running'}, schedule_err='AccessDeniedException')
        with self.led.locked():
            self.assertEqual(burst.reconcile(self.cfg, aws, self.led, burst.now()), [])
        self.assertEqual(self.events('scheduled'), [])
        self.assertEqual(aws.calls.count(('scheduler', 'create-schedule')), 1)

    def test_an_entry_without_a_schedule_deletes_none(self):
        self.launched('i-1', 'a')
        aws = FakeAWS(states={'i-1': 'running'})
        burst.terminate_and_close(self.cfg, aws, self.led, ['i-1'])
        self.assertNotIn(('scheduler', 'delete-schedule'), aws.calls)

    def test_the_dry_run_checks_the_schedules_role_exists(self):
        aws = FakeAWS()
        seen = []
        aws.call = lambda *a, dry=False: seen.append(a[:2]) or burst.Res(True, None, 'DryRunOperation')
        self.assertEqual(self.go(aws, dry_run=True), 0)
        self.assertIn(('iam', 'get-role'), seen)
        self.assertIn(('scheduler', 'get-schedule-group'), seen)


class KeptInstances(KeptBase):
    """313: a ready instance whose job fails, or whose run is stopped, waits for a restart."""

    def test_a_failed_job_keeps_its_instance(self):
        aws = Running()
        self.assertEqual(self.job(aws, (3, 60)), 3)
        self.assertNotIn(('terminate', ('i-new',)), aws.calls)
        e = self.led.entries()[self.events('intent')[0]['id']]
        self.assertTrue(e['ready'] and e['parked'])
        self.assertIsNone(e.get('end'))
        self.assertTrue(os.path.isfile(os.path.join(burst.kept_dir(self.cfg, e['id']), 'login')))
        park = Remote.last.scripts[-1]
        self.assertIn(f'sudo tee {burst.IDLE_FILE}', park)
        self.assertIn('systemctl stop burst-job', park)
        self.assertIn('frontier-burst-i-new', aws.schedules)                # the schedule stays with it

    def test_a_stopped_run_keeps_its_instance(self):
        aws = Running()
        self.assertEqual(self.job(aws, burst.Stop('SIGINT')), 130)
        self.assertEqual(len(self.events('parked')), 1)
        self.assertNotIn(('terminate', ('i-new',)), aws.calls)

    def test_a_job_that_exits_0_ends_its_instance(self):
        aws = Running()
        self.assertEqual(self.job(aws, (0, 60)), 0)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(self.events('parked'), [])
        self.assertEqual(aws.schedules, {})
        self.assertEqual(os.listdir(self.d.name).count('kept'), 0)

    def test_an_instance_that_never_became_ready_ends(self):
        aws = Running()
        with mock.patch.object(Remote, 'run', lambda s, script, **k: mock.Mock(
                returncode=1 if 'nft list' in script else 0, stdout=b'')):
            self.assertEqual(self.job(aws, (3, 60)), 1)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(self.events('ready'), [])
        self.assertEqual(self.events('parked'), [])

    def test_an_instance_near_its_deadline_ends(self):
        aws = Running()
        self.assertEqual(self.job(aws, (3, 60), hours=0.05), 3)               # 3 minutes: inside REUSE_MARGIN
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(self.events('parked'), [])

    def test_an_instance_gone_mid_job_is_closed_not_kept(self):
        aws = Running()

        def interrupted(*a):
            aws.states['i-new'] = 'terminated'
            raise RuntimeError('i-new is terminated: a spot interruption or an outside termination ended the job')
        self.assertEqual(self.job(aws, interrupted), 1)
        self.assertEqual(self.events('parked'), [])
        self.assertTrue(self.events('closed'))

    def test_a_restart_of_the_same_job_reuses_the_instance(self):
        first = Running()
        self.job(first, (3, 60))
        lid = self.events('intent')[0]['id']
        again = Running(states={'i-new': 'running'}, schedule_err='ConflictException: exists')
        self.assertEqual(self.job(again, (0, 60), cmd='python3 fixed.py', setup='uv sync'), 0)
        self.assertNotIn(('ec2', 'run-instances'), again.calls)
        self.assertEqual(self.setups[1], 0)          # network setup, which points SSH at this Mac, before the claim
        self.assertEqual(len(self.uploads), 2)                              # the restart sends every upload again
        self.assertEqual([e['id'] for e in self.events('claimed')], [lid])
        reclaim = ' '.join(Remote.last.scripts)
        self.assertIn(f'sudo rm -f {burst.IDLE_FILE}', reclaim)
        self.assertIn('rm -f .burst/exit', reclaim)
        self.assertIn('mv .burst/log .burst/log.prev', reclaim)
        self.assertIn(('terminate', ('i-new',)), again.calls)              # exit 0 ends it
        self.assertEqual(len(self.events('intent')), 1)
        self.assertEqual(self.led.entries()[lid]['deadline'], self.events('intent')[0]['deadline'])
        self.assertFalse(os.path.exists(burst.kept_dir(self.cfg, lid)))

    def test_a_restart_with_hours_needs_that_much_left(self):
        self.job(Running(), (3, 60))                                         # H = 3 h
        aws = Running(states={'i-new': 'running'})
        self.job(aws, (3, 60), hours=4.0)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertIn(('ec2', 'run-instances'), aws.calls)
        again = Running(states={'i-new': 'running'})
        self.job(again, (3, 60), hours=1.0)                                  # the new instance has 4 h
        self.assertNotIn(('ec2', 'run-instances'), again.calls)

    def test_another_kind_launches_a_new_instance_and_leaves_the_kept_one(self):
        self.job(Running(), (3, 60))
        other = Running(states={'i-new': 'running'})
        other.call = mock.Mock(wraps=other.call)
        self.job(other, (3, 60), kind='another job')
        self.assertIn(('ec2', 'run-instances'), other.calls)
        self.assertEqual(self.events('claimed'), [])

    def test_a_kept_instance_short_of_time_is_ended_and_a_new_one_launched(self):
        self.job(Running(), (3, 60), hours=2.0)
        aws = Running(states={'i-new': 'running'})
        self.job(aws, (3, 60))                                               # needs 2M = 120 min left
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertIn(('ec2', 'run-instances'), aws.calls)
        self.assertEqual(self.events('claimed'), [])

    def test_a_restart_keeps_the_last_ready_runs_results(self):
        self.job(Running(), burst.Stop('SIGINT'), results='out/a')
        lid = self.events('intent')[0]['id']
        self.assertEqual(self.led.entries()[lid]['keptResults'], 'out/a')
        seen = {}

        def dies_mid_job(*a):       # what a restart after this run would keep, were it killed here
            seen['keep'] = self.led.entries()[lid]['keptResults']
            raise burst.Stop('SIGKILL stand-in')
        self.job(Running(states={'i-new': 'running'}), dies_mid_job, results='out/b')
        self.assertTrue(any('-path ./out/a -type d' in x for x in Remote.last.scripts))   # its wipe kept out/a
        self.assertEqual(seen['keep'], 'out/b')                             # recorded once its wipe was done

    def test_a_reuse_whose_wipe_fails_ends_the_instance(self):
        self.job(Running(), (3, 60))
        aws = Running(states={'i-new': 'running'})
        with mock.patch.object(Remote, 'run', lambda s, script, **k: mock.Mock(
                returncode=1 if '-empty -delete' in script else 0, stdout=b'')):
            self.assertEqual(self.job(aws, (0, 60)), 1)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(len(self.events('parked')), 1)                     # the first run's only
        self.assertTrue(any('clearing ~/job' in str(c) for c in burst.say.call_args_list))

    def test_a_reuse_without_its_schedule_ends_the_instance(self):
        self.job(Running(), (3, 60))
        aws = Running(states={'i-new': 'running'}, schedule_err='AccessDeniedException')
        self.assertEqual(self.job(aws, (0, 60)), 1)
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(len(self.events('parked')), 1)                     # the first run's only

    def test_the_reaper_ends_a_kept_instance_idle_past_its_limit(self):
        self.job(Running(), (3, 60))
        e = self.led.entries()[self.events('intent')[0]['id']]
        aws = FakeAWS(live=[live('i-new', deadline=burst.parse_time(e['deadline']))], states={'i-new': 'running'})
        aws.schedules['frontier-burst-i-new'] = ()
        later = burst.now() + dt.timedelta(minutes=31)
        with mock.patch.object(burst, 'AWS', lambda c: aws), mock.patch.object(burst, 'now', lambda: later), \
                mock.patch('builtins.print'):
            with self.assertRaises(SystemExit):
                burst.cmd_reap(self.cfg, mock.Mock(all=False, dry_run=False))
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(aws.schedules, {})
        self.assertFalse(os.path.exists(burst.kept_dir(self.cfg, e['id'])))

    def test_off_ends_a_kept_instance_and_deletes_its_schedule(self):
        self.job(Running(), (3, 60))
        aws = FakeAWS(states={'i-new': 'running'})
        aws.schedules['frontier-burst-i-new'] = ()
        with mock.patch.object(burst, 'AWS', lambda c: aws), \
                mock.patch.object(burst, 'not_terminated', lambda a: [('i-new', 'running')]), \
                mock.patch.object(burst, 'wait_terminated', lambda a, i: []), \
                mock.patch.object(burst, 'teardown', lambda *a, **k: 0), \
                mock.patch.object(burst, 'uninstall_reaper', lambda cfg: 'removed'), \
                mock.patch.object(burst, 'reaper_loaded', lambda c: True), mock.patch('builtins.print'):
            with self.assertRaises(SystemExit):
                burst.cmd_off(self.cfg, mock.Mock(dry_run=False))
        self.assertIn(('terminate', ('i-new',)), aws.calls)
        self.assertEqual(aws.schedules, {})

    def test_status_names_a_kept_instance(self):
        self.job(Running(), (3, 60))
        e = self.led.entries()[self.events('intent')[0]['id']]
        aws = FakeCloud(self.cfg)
        aws.live_instances = lambda: [live('i-new', deadline=burst.parse_time(e['deadline']))]
        with mock.patch.object(burst, 'AWS', lambda c: aws), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            burst.cmd_status(self.cfg, mock.Mock())
        self.assertTrue(any("kept for a restart of --kind 'test job'" in str(c) for c in pr.call_args_list))
        burst.shutil.rmtree(burst.kept_dir(self.cfg, e['id']))              # no key pairs: no restart can claim it
        with mock.patch.object(burst, 'AWS', lambda c: aws), mock.patch.object(burst, 'reaper_loaded', lambda c: True), \
                mock.patch('builtins.print') as pr:
            burst.cmd_status(self.cfg, mock.Mock())
        self.assertTrue(any('idle, its run gone without keeping it' in str(c) for c in pr.call_args_list))



class Idle(unittest.TestCase):
    """When a kept instance counts as idle, which restart may claim it, and when the reaper ends it."""

    def ready(self, **kw):
        return dict(entry('k'), **dict({'instance': 'i-k', 'ready': burst.ts(at(12, 5)), 'jobKey': 'key', 'pid': 1234}, **kw))

    def test_idle_from_the_park_or_from_its_owners_exit(self):
        dead, alive = (lambda pid: False), (lambda pid: True)
        self.assertEqual(burst.idle_since(self.ready(parked=burst.ts(at(12, 30))), alive), at(12, 30))
        self.assertIsNone(burst.idle_since(self.ready(), alive))                  # its run is still going
        self.assertEqual(burst.idle_since(self.ready(), dead), at(12, 5))
        self.assertEqual(burst.idle_since(self.ready(claimed=burst.ts(at(12, 40))), dead), at(12, 40))
        self.assertIsNone(burst.idle_since(dict(entry('k'), instance='i-k', parked=burst.ts(at(12))), dead))  # never ready
        self.assertIsNone(burst.idle_since(self.ready(parked=burst.ts(at(12, 30)), end=burst.ts(at(13))), dead))

    def test_the_reaper_ends_an_instance_idle_past_its_limit(self):
        es = {'k': self.ready(parked=burst.ts(at(12, 30)))}
        lv = [live('i-k', deadline=at(14))]
        self.assertEqual(CFG['idleLimitMinutes'], 30)
        self.assertEqual(burst.reap_targets(CFG, es, lv, at(12, 59), False), [])
        self.assertEqual(burst.reap_targets(CFG, es, lv, at(13, 1), False), ['i-k'])

    def test_a_restart_claims_only_before_the_reuse_margin(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(CFG, stateDir=d)
            e = self.ready(parked=burst.ts(at(12, 30)))
            os.makedirs(burst.kept_dir(cfg, 'k'))
            open(os.path.join(burst.kept_dir(cfg, 'k'), 'login'), 'w').close()
            need = dt.timedelta(minutes=30)
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'key', need, at(12, 50)), [(e, True)])
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'key', need, at(12, 56)), [])    # ends at 13:00
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'other', need, at(12, 50)), [])
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'key', dt.timedelta(hours=2), at(12, 50)), [(e, False)])
            os.remove(os.path.join(burst.kept_dir(cfg, 'k'), 'login'))
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'key', need, at(12, 50)), [])    # no key pair to log in

    def test_a_run_in_progress_is_not_claimed(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(CFG, stateDir=d)
            os.makedirs(burst.kept_dir(cfg, 'k'))
            open(os.path.join(burst.kept_dir(cfg, 'k'), 'login'), 'w').close()
            e = self.ready(pid=os.getpid())
            self.assertEqual(burst.kept_for(cfg, {'k': e}, 'key', dt.timedelta(0), at(12, 10)), [])

    def test_the_same_job(self):
        k = burst.job_key(CFG, 'c7g.4xlarge', 'bench')
        self.assertEqual(k, burst.job_key(dict(CFG), 'c7g.4xlarge', 'bench'))
        self.assertNotEqual(k, burst.job_key(CFG, 'c7g.8xlarge', 'bench'))
        self.assertNotEqual(k, burst.job_key(CFG, 'c7g.4xlarge', 'sweep'))
        self.assertNotEqual(k, burst.job_key(dict(CFG, bootstrap=CFG['bootstrap'] + ' gcc'), 'c7g.4xlarge', 'bench'))

    def test_the_instance_powers_off_past_its_idle_limit(self):
        u = burst.user_data(CFG, at(14), 'k', 'ssh-ed25519 AAAA x', 'ssh-ed25519 LOGIN run')
        self.assertIn(f'[ ! -f {burst.IDLE_FILE} ] || [ \\"$n\\" -lt \\"$(cat {burst.IDLE_FILE})\\" ] || '
                      '/usr/bin/systemctl poweroff --no-block', u)

    def test_a_kept_instance_counts_each_run_on_it(self):
        ev = [dict(entry(), event='intent'), {'event': 'launched', 'id': 'a', 'instance': 'i-1'},
              {'event': 'ready', 'id': 'a', 'at': burst.ts(at(12, 5))},
              {'event': 'egress', 'id': 'a', 'gb': 0.75}, {'event': 'parked', 'id': 'a', 'at': burst.ts(at(12, 30))},
              {'event': 'claimed', 'id': 'a', 'at': burst.ts(at(12, 40)), 'pid': 1, 'logGb': 0.05},
              {'event': 'egress', 'id': 'a', 'gb': 0.75}]
        e = burst.fold(ev)['a']
        self.assertEqual((e['egressGb'], e['parks'], e['parked']), (1.5, 1, None))
        self.assertAlmostEqual(e['otherEgressGb'], burst.other_egress_gb(CFG) + 0.05)
        self.assertGreater(burst.charge(CFG, e, T0), burst.charge(CFG, entry(), T0))
        done = dict(e, end=burst.ts(at(13)), jobSeconds=60)
        self.assertIsNone(burst.overhead_of(done))                         # its time includes waiting

    def test_results_downloaded_by_each_run_add_up_against_the_allowance(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = dict(CFG, stateDir=d, capPer24h=1000)
            led = burst.Ledger(d)
            with led.locked():
                led.append(dict(entry('r', allowance=1.0), event='intent'))
                led.append({'event': 'egress', 'id': 'r', 'gb': 0.75})
            with mock.patch.object(burst, 'results_size_gb', return_value=0.75), \
                    mock.patch.object(burst, 'download'), mock.patch.object(burst, 'say'):
                burst.fetch_results(cfg, led, mock.Mock(), 'r', 'out:' + d, 'i-5')
            self.assertEqual(led.entries()['r']['egressGb'], 1.5)
            with mock.patch.object(burst, 'results_size_gb', return_value=0.75), \
                    mock.patch.object(burst, 'download') as dl, mock.patch.object(burst, 'say'):
                burst.fetch_results(dict(cfg, capPer24h=0.0), led, mock.Mock(), 'r', 'out:' + d, 'i-5')
            dl.assert_not_called()                                          # 0.75 GB more would pass a $0 cap


class JobUserBox:
    """Stands in for Box on this machine with ~/job in a temporary directory. It runs only what goes
    through as_job, as the job user's commands; the rest (sudo, systemctl) it records and skips."""

    def __init__(self, job):
        self.job, self.skipped = job, []

    def as_job(self, script):
        return 'AS-JOB ' + script

    def run(self, script, stdin=None, capture=False, check=True):
        if not script.startswith('AS-JOB '):
            self.skipped.append(script)
            return mock.Mock(returncode=0, stdout=b'')
        p = subprocess.run(['/bin/bash', '-c', script[len('AS-JOB '):]], capture_output=True)
        if check and p.returncode:
            raise RuntimeError(p.stderr.decode())
        return p


class Wipe(unittest.TestCase):
    """A reuse empties ~/job but .burst, as the job user, and follows no symlink."""

    def test_a_reuse_leaves_only_burst_s_own_files(self):
        with tempfile.TemporaryDirectory() as job, tempfile.TemporaryDirectory() as elsewhere:
            def put(name, text='left'):
                os.makedirs(os.path.dirname(os.path.join(job, name)), exist_ok=True)
                with open(os.path.join(job, name), 'w') as f:
                    f.write(text)
            with open(os.path.join(elsewhere, 'sentinel'), 'w') as f:
                f.write('keep')
            for name in ('out/r.csv', 'ckpt/step-9.pt', 'repo/lib/b.py', 'repo/.venv/bin/python', 'top.txt',
                         'ro/sub/f', 'locked/in/g', '.burst/log', '.burst/run.sh'):
                put(name)
            os.symlink(elsewhere, os.path.join(job, 'link'))
            os.symlink(elsewhere, os.path.join(job, 'repo', 'lib', 'link'))
            os.chmod(os.path.join(job, 'ro', 'sub'), 0o555)
            os.chmod(os.path.join(job, 'ro'), 0o555)                        # the job made it read-only
            os.chmod(os.path.join(job, 'locked'), 0)                         # and this one unreadable
            burst.reclaim(JobUserBox(job))
            self.assertEqual(sorted(os.listdir(job)), ['.burst'])
            self.assertEqual(sorted(os.listdir(os.path.join(job, '.burst'))), ['log.prev', 'run.sh'])
            self.assertEqual(os.listdir(elsewhere), ['sentinel'])           # nothing followed through a link

    def test_the_kept_runs_results_survive_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as job, tempfile.TemporaryDirectory() as elsewhere:
            def put(name, text='left'):
                os.makedirs(os.path.dirname(os.path.join(job, name)), exist_ok=True)
                with open(os.path.join(job, name), 'w') as f:
                    f.write(text)
            for name in ('out/ckpt/step-9.pt', 'out/ckpt/sub/meta.json', 'out/other.csv', 'repo/a.py', '.burst/log'):
                put(name)
            os.chmod(os.path.join(job, 'out', 'ckpt'), 0o555)               # read-only, as a job may leave it
            burst.reclaim(JobUserBox(job), burst.kept_results('out/ckpt:./local'))
            left = sorted(os.path.relpath(os.path.join(r, n), job) for r, ds, fs in os.walk(job) for n in fs)
            self.assertEqual(left, ['.burst/log.prev', 'out/ckpt/step-9.pt', 'out/ckpt/sub/meta.json'])
            # results reached through a symlink are not kept, and the link's target is untouched
            os.symlink(elsewhere, os.path.join(job, 'lnk'))
            with open(os.path.join(elsewhere, 'sentinel'), 'w') as f:
                f.write('keep')
            burst.reclaim(JobUserBox(job), 'lnk')
            self.assertEqual(sorted(os.listdir(job)), ['.burst'])
            self.assertEqual(os.listdir(elsewhere), ['sentinel'])
            # nor through a symlinked parent: out -> elsewhere, keep out/ckpt
            os.makedirs(os.path.join(elsewhere, 'ckpt'))
            with open(os.path.join(elsewhere, 'ckpt', 'step'), 'w') as f:
                f.write('theirs')
            os.symlink(elsewhere, os.path.join(job, 'out'))
            burst.reclaim(JobUserBox(job), 'out/ckpt')
            self.assertEqual(sorted(os.listdir(job)), ['.burst'])
            self.assertEqual(sorted(os.listdir(elsewhere)), ['ckpt', 'sentinel'])
            self.assertEqual(os.listdir(os.path.join(elsewhere, 'ckpt')), ['step'])

    def test_kept_results_stay_inside_the_job_directory(self):
        cases = {None: None, 'out': 'out', 'out/:x': 'out', './a/b/': 'a/b', '..ck': '..ck', '.': None,
                 '../x': None, '..': None, '/x': None, '.burst': None, '.burst/x': None, 'run*': None}
        self.assertEqual({x: burst.kept_results(x) for x in cases}, cases)


if __name__ == '__main__':
    unittest.main()
