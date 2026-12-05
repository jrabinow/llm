#!/usr/bin/env python3
"""frontier-burst: run one CPU-heavy job on a short-lived EC2 spot instance, within a hard spend cap.

  frontier-burst on [--by NAME] | off [--dry-run] | approve-installs [--by NAME]
  frontier-vpc-setup [--dry-run]
  frontier-vpc-teardown [--dry-run]
  frontier-burst run --kind LABEL --est-minutes M [--est-setup-minutes S] [--hours H]
                     (--up DIR[:DEST] | --up-untracked DIR[:DEST])... --cmd CMD
                     [--setup CMD] [--results PATH[:LOCAL]] [--results-gb N] [--type T]
                     [--max-price P] [--dry-run]
  frontier-burst status | reap [--all] [--dry-run] | prices [TYPES] | ledger [--all]

frontier-vpc-setup creates, once, the network every run launches into: a VPC of its own with an
internet gateway, one public subnet per zone and a security group allowing SSH from this machine
only; a rerun repairs a partial setup. frontier-vpc-teardown deletes that network, and only what
setup's identity record names. Both are this file, run under those names. Setup's dry run reports
what exists and plans only what is missing.

The identity record is <stateDir>/network.json: the account, the region, a nonce, and the id and
attributes of each network resource setup created, written as soon as EC2 returns the id. Setup tags
every network resource with the burst tags and the nonce (burst:nonce), and reuses only what the
record names. Setup refuses when:
  - the record is for another account or region;
  - a VPC or internet gateway in the region carries the burst tags but the record doesn't name it,
    the default VPC aside;
  - a recorded VPC, internet gateway or route table has lost its tags.
Teardown deletes a resource only when its id, VPC, CIDR, zone or name, and tags with the nonce all
match the record. Once the network is gone it deletes the record. Before its first step, teardown
refuses when any of these checks fails:
  - the record is for this account and region;
  - each recorded resource matches its record;
  - no other VPC or internet gateway in the region carries the burst tags, the default VPC aside;
  - the recorded internet gateway is attached to no VPC but the recorded one;
  - the VPC holds, of the kinds checked, only the recorded resources and what EC2 makes with every
    VPC (the main route table, the `default` security group and the default network ACL). The kinds
    checked are subnets, route tables, security groups, internet gateways, network interfaces,
    network ACLs, VPC endpoints, NAT gateways, egress-only internet gateways, virtual private
    gateways and peering connections that aren't deleted, rejected, expired or failed.
Teardown checks no other kind of resource, and looks for burst tags only on VPCs and internet
gateways in the configured region. Anything else that depends on the network, such as a carrier
gateway, a VPC Lattice association or an edge association on the route table, meets only the delete
call it blocks. If that call refuses, teardown stops there, with the steps before it done, and a
rerun continues once the blocker is cleared. If delete-vpc, the last step, doesn't refuse, the
resource goes with the VPC or is left without it.

`on` records the user's activation of burst mode and installs the reaper, the launchd job in this
directory; `run` refuses while burst mode is off or expired. Turning burst mode on approves launches
within the cap and no install. The user approves the instance's installs separately, by their exact
commands: `dnf install -y -q nftables` at first boot, then `bootstrap` in config.json. One approval
covers every run until either command changes; then `run` refuses until the user approves the new
commands. `status` lists both, and `approve-installs` records the user's approval. Each install a
job makes, in --setup or --cmd, goes to the user with its exact command, as
rules/environment/package-management.md says. Start no such run until the user has approved them;
`run` can't check this itself. Burst mode expires `idleExpiryHours` after the later of its
activation and the last run, and never while a run is open or an instance is kept for a restart.
`run` sets the network up itself (frontier-vpc-setup's logic, which repairs what is missing). `off`
terminates every instance the ledger recorded launching, waits until each is terminated, tears the
network down, then uninstalls the reaper. A burst-tagged instance the ledger did not record
launching isn't burst's to end, so `off` leaves it running. While it lives, teardown refuses and
each `reap` pass retries `off`. An `off` that stops partway leaves <stateDir>/off-pending.json, and
every `reap` pass reruns it until teardown completes. A run refuses when its estimated job time M is
under smallTaskFactor x the median overhead (boot, `--setup`, upload, download and terminate) of
past runs whose instance was never kept, plus this job's own setup (--est-setup-minutes): a burst
pays only when the job dwarfs it. The job's recorded time starts once the setup has finished.
Without --hours, H is 2M + S + the median overhead, rounded up to whole hours, at most maxHours.
Each ledger entry records the run's --kind and the first 200 characters of its --cmd.

`run` runs one job on a spot instance, new or kept for a restart. A new one's hard deadline is
launch + H hours. `run` uploads the directories into the job user's ~/job, runs the setup and the
command there detached from the SSH session, and downloads the results. A job that exits 0 ends its
instance, and so does a run that stops before the instance is ready: SSH up, network limits checked,
bootstrap run. After that, a failed job, an error, Ctrl-C, SIGTERM or SIGHUP stops the job and keeps
the instance for a restart, recorded in the ledger. A kept instance ends `idleLimitMinutes` after it
went idle, or at its deadline if sooner. A restart of the same job reuses it: the same --kind,
instance type and install commands, with at least H left before the deadline when --hours is given,
else 2M + S minutes. Its ~/job starts empty but for burst's own .burst and the --results directory
of the last run on it to get past its wipe or bootstrap. A restart that changes --results finds the
new path empty. Every upload is sent again, and --setup reruns. A restart that needs checkpoints
keeps them under --results or uploads them again. The deadline never moves. A matching instance with
too little time left is ended, and the restart launches a new one.

Three layers end each instance at its deadline. On the instance, a systemd timer re-arms at every
boot and checks every minute; it also powers off past the idle limit. The job runs as a user without
sudo, so it cannot cancel either. In AWS, a one-time EventBridge Scheduler schedule, which `run`
creates in `scheduleGroup` at launch, terminates that instance id at its deadline. A reconcile gives
one to any instance the ledger recorded launching that lacks it. A run whose schedule can't be
created ends its instance and exits 1. On this Mac, `reap`, run every 15 minutes by the reaper,
terminates any instance the ledger recorded launching once it is past its deadline or its idle
limit, and runs `off` once burst mode has expired or while an `off` is unfinished. Closing an
instance's ledger entry deletes its schedule; a schedule left behind fires on an instance already
gone, then deletes itself. The job user cannot reach the instance metadata service, and its own
outbound traffic is capped at `jobEgressGb` by an nftables quota.

The schedule runs as `schedulerRole` in config.json, a role the user creates once with the group.
Only schedules in that group may assume it, and it may only terminate instances carrying both burst
tags. So that an instance left running is noticed, an AWS Budgets alert on the account, which the
user sets up once, emails them when the account's spend passes its monthly limit.

The reaper needs live credentials for `profile` in config.json. Once that sign-in lapses, every
reaper pass fails: no instance past its deadline is terminated from here, and no `off` runs at
expiry. `status` then opens with an AWS PROBLEM line naming the sign-in, shows the reaper's last
pass and burst mode from this Mac, and exits 1. That lasts until the user signs in again. Each
instance's own timer still ends it at its deadline, unless its OS fails before or while the timer
runs. Its AWS schedule ends it once it has one, at launch or at the next reconcile. The budget alert
is the backstop. The network left up holds nothing billed while idle: a VPC, an internet gateway, a route
table, subnets and a security group, with no NAT gateway or Elastic IP. An instance's public address
and volume end with it.

The cap is a rolling 24 hours: a launch is refused if the full charge of every ledger entry still
inside the last 24 hours, plus the new run's full charge, would pass `capPer24h`. A run's charge is
one figure, used both for the check and in the ledger: (max spot price + public IPv4 + its EBS
volume, per hour) x (H + marginMinutes), plus its data out at the data-out price: the results
allowance (or the results downloaded over all its runs, if larger), the job's capped outbound
traffic, and the log of each run on it.

Settings live in config.json beside this file (FRONTIER_BURST_CONFIG names another). The ledger
is <stateDir>/ledger.jsonl, append-only, written only under <stateDir>/ledger.lock. One more lock,
<stateDir>/mode.lock, serialises `on`, `off`, and `run` from its burst-mode check through network
setup to the launch or the claim of a kept instance, so no run starts after an `off` has begun and
no two runs set the network up at once. Each reaper pass records its time and outcome in
<stateDir>/reaper-pass.json.

Each run generates two key pairs: the instance's SSH host key and the key `run` logs in with,
whose public half goes into the user-data. Anyone in the account who can read instance attributes
can read a run's user-data, and so the host key. That key only guards the SSH connection to that
one short-lived instance. Both pairs are discarded with it; while it is kept for a restart they wait
in <stateDir>/kept/<ledger id>/.
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import fnmatch
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

PROG = 'frontier-burst'
HERE = os.path.dirname(os.path.realpath(__file__))
UTC = dt.timezone.utc
LIVE_STATES = ['pending', 'running', 'stopping', 'stopped']
GONE_STATES = ('shutting-down', 'terminated')
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
INTENT_GRACE = dt.timedelta(minutes=10)    # an unresolved launch counts until this long has passed
VANISH_GRACE = dt.timedelta(hours=2)       # a describe-by-id NotFound counts as gone only after this
REAP_GRACE = dt.timedelta(minutes=2)
REUSE_MARGIN = dt.timedelta(minutes=5)     # no instance is kept, or claimed, this close to its end
JOB = '/home/{user}/job'
NONCE_TAG = 'burst:nonce'
NFT_INSTALL = 'dnf install -y -q nftables'   # run as root at first boot, before the job user's limits load
IDLE_FILE = '/etc/burst-idle-until'          # a kept instance powers off past the epoch in it
SCHEDULE_TARGET = 'arn:aws:scheduler:::aws-sdk:ec2:terminateInstances'


class Stop(Exception):
    """A signal asked the run to stop; the finally clauses clean up."""


LAST_ERROR = []


def die(msg, code=2):
    LAST_ERROR[:] = [msg]
    print(f'{PROG}: {msg}', file=sys.stderr, flush=True)
    sys.exit(code)


def say(msg):
    print(f'{PROG} {dt.datetime.now(dt.timezone.utc):%H:%M:%S}Z: {msg}', file=sys.stderr, flush=True)


def load_config():
    path = os.environ.get('FRONTIER_BURST_CONFIG', os.path.join(HERE, 'config.json'))
    with open(path) as f:
        c = json.load(f)
    c['stateDir'] = os.path.expanduser(c['stateDir'])
    return c


def now():
    return dt.datetime.now(UTC)


def ts(t):
    return t.astimezone(UTC).isoformat(timespec='seconds')


def parse_time(s):
    t = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
    return t if t.tzinfo else t.replace(tzinfo=UTC)


# ---------------------------------------------------------------- money (pure)

def hourly_rate(cfg, max_price, volume_gb):
    return max_price + cfg['ipv4PerHour'] + volume_gb * cfg['ebsGbMonth'] / 730


def charge(cfg, e, at):
    """The dollars an entry counts against the cap at time `at`. Open: to its deadline, or to now
    once it is past it; closed: to its observed end. Either way plus marginMinutes, and its results
    allowance or the measured results, whichever is larger. A launch shown to have created nothing
    counts nothing."""
    if e.get('failed'):
        return 0.0
    start, deadline = parse_time(e['start']), parse_time(e['deadline'])
    end = parse_time(e['end']) if e.get('end') else max(deadline, at)
    hours = max(0.0, (end - start).total_seconds() / 3600) + cfg['marginMinutes'] / 60
    egress = (max(e['resultsAllowanceGb'], e.get('egressGb', 0.0)) + e['otherEgressGb']) * cfg['egressPerGb']
    return hourly_rate(cfg, e['maxPrice'], e['volumeGb']) * hours + egress


def counts_now(e, at):
    """Whether the entry falls inside the rolling 24 hours: open, or closed within them."""
    if e.get('failed'):
        return False
    return not e.get('end') or parse_time(e['end']) > at - dt.timedelta(hours=24)


def spend(cfg, ledger_entries, at):
    return sum(charge(cfg, e, at) for e in ledger_entries.values() if counts_now(e, at))


def other_egress_gb(cfg):
    """Data out besides the results: the job's own traffic (capped on the instance) and the log."""
    return cfg['jobEgressGb'] + cfg['logCapMb'] / 1000


def new_entry(cfg, lid, itype, zone, spot, max_price, hours, start, allowance_gb):
    return {'id': lid, 'type': itype, 'zone': zone, 'spotPrice': spot, 'maxPrice': max_price,
            'hours': hours, 'start': ts(start), 'deadline': ts(start + dt.timedelta(hours=hours)),
            'volumeGb': cfg['volumeGb'], 'resultsAllowanceGb': allowance_gb,
            'otherEgressGb': other_egress_gb(cfg)}


def end_of(at, deadline, ended):
    """When a gone instance ended: the time EC2 reports, else no later than its deadline."""
    return ended if ended else min(at, deadline)


def fold(events):
    """Ledger events, in order, as {id: entry}."""
    out = {}
    for ev in events:
        k, lid = ev.get('event'), ev.get('id')
        if k in ('intent', 'adopted'):
            out[lid] = {x: v for x, v in ev.items() if x != 'event'}
        elif lid not in out:
            continue
        elif k == 'launched':
            out[lid]['instance'] = ev['instance']
        elif k == 'failed':
            out[lid]['failed'] = True
        elif k == 'closed':
            out[lid]['end'] = ev['end']
        elif k == 'egress':      # one per run on the instance
            out[lid]['egressGb'] = out[lid].get('egressGb', 0.0) + ev['gb']
        elif k == 'ready':      # at launch, and again after each reuse's wipe
            out[lid].update(ready=ev['at'], keptResults=ev.get('results'))
        elif k == 'parked':
            out[lid].update(parked=ev['at'], parks=out[lid].get('parks', 0) + 1)
        elif k == 'claimed':
            out[lid].update(parked=None, pid=ev['pid'], claimed=ev['at'])
            out[lid]['otherEgressGb'] += ev.get('logGb', 0.0)
        elif k == 'scheduled':
            out[lid]['schedule'] = ev['name']
        elif k == 'job':
            out[lid].update(jobSeconds=ev.get('seconds'), exit=ev.get('exit'))
        elif k == 'timing':
            out[lid].update(overheadSeconds=ev['overheadSeconds'], estMinutes=ev.get('estMinutes'))
    return out


def overhead_of(e):
    """Seconds of a finished run spent on anything but the job: launch to job start, job end to
    terminated. None for a run without both a job record and an end, and for an instance ever kept
    for a restart, whose time includes waiting."""
    if e.get('overheadSeconds') is not None:
        return e['overheadSeconds']
    if e.get('parks'):
        return None
    if e.get('end') and e.get('jobSeconds') is not None and not e.get('failed'):
        return (parse_time(e['end']) - parse_time(e['start'])).total_seconds() - e['jobSeconds']
    return None


def overhead_median(cfg, entries, last=20):
    """(median overhead in seconds, how many runs it rests on); the seed when no run has finished."""
    xs = [x for x in (overhead_of(e) for e in sorted(entries.values(), key=lambda e: e['start'])) if x is not None][-last:]
    if not xs:
        return float(cfg['overheadSeedSeconds']), 0
    xs.sort()
    mid = len(xs) // 2
    return (xs[mid] if len(xs) % 2 else (xs[mid - 1] + xs[mid]) / 2), len(xs)


def min_worthwhile_minutes(cfg, entries, setup_minutes=0.0):
    """The smallest --est-minutes worth a burst: smallTaskFactor x (the median overhead + this job's
    own setup)."""
    return cfg['smallTaskFactor'] * (overhead_median(cfg, entries)[0] / 60 + setup_minutes)


def default_hours(cfg, entries, est_minutes, setup_minutes):
    """H when --hours is not given: 2M + S + the median overhead, rounded up to whole hours, at most
    maxHours."""
    minutes = 2 * est_minutes + setup_minutes + overhead_median(cfg, entries)[0] / 60
    return float(min(cfg['maxHours'], max(1, math.ceil(minutes / 60))))


def overhead_line(cfg, entries):
    med, n = overhead_median(cfg, entries)
    basis = f'{n} finished run{"s" if n != 1 else ""}' if n else 'the seed in config.json'
    return (f'overhead median {med:.0f} s ({basis}); the smallest worthwhile --est-minutes is '
            f'{min_worthwhile_minutes(cfg, entries):.1f} with no setup, plus {cfg["smallTaskFactor"]} x S')


def untracked_charge(cfg, inst, at):
    """A live tagged instance the ledger lacks, as an entry built from its tags, or None."""
    if inst['maxPrice'] is None or inst['deadline'] is None:
        return None
    return {'id': 'adopt-' + inst['instance'], 'instance': inst['instance'], 'type': inst['type'],
            'maxPrice': inst['maxPrice'], 'start': ts(inst['launch']), 'deadline': ts(inst['deadline']),
            'hours': None, 'volumeGb': inst['volumeGb'] or cfg['volumeGb'],
            'resultsAllowanceGb': cfg['egressAllowanceGb'], 'otherEgressGb': other_egress_gb(cfg), 'adopted': True}


# ---------------------------------------------------------------- ledger

class Ledger:
    def __init__(self, state_dir):
        os.makedirs(state_dir, mode=0o700, exist_ok=True)
        self.path = os.path.join(state_dir, 'ledger.jsonl')
        self.lock_path = os.path.join(state_dir, 'ledger.lock')
        self.held = False

    def events(self):
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path) as f:
            for n, line in enumerate(f, 1):
                if line.strip():
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        die(f'{self.path}:{n} is not JSON; fix that line')
        return out

    def entries(self):
        return fold(self.events())

    def append(self, event):
        assert self.held, 'the ledger is written only under its lock'
        with open(self.path, 'a') as f:
            f.write(json.dumps(event, sort_keys=True) + '\n')
            f.flush()
            os.fsync(f.fileno())

    @contextlib.contextmanager
    def locked(self):
        with open(self.lock_path, 'w') as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            self.held = True
            try:
                yield self
            finally:
                self.held = False
                fcntl.flock(f, fcntl.LOCK_UN)


class StateLock:
    """<stateDir>/mode.lock: held by `on`, `off`, and `run` from its burst-mode check to its launch."""

    def __init__(self, cfg):
        os.makedirs(cfg['stateDir'], mode=0o700, exist_ok=True)
        self.path = os.path.join(cfg['stateDir'], 'mode.lock')
        self.f = None

    def acquire(self):
        self.f = open(self.path, 'w')
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def release(self):
        if self.f:
            fcntl.flock(self.f, fcntl.LOCK_UN)
            self.f.close()
            self.f = None

    def __enter__(self):
        self.acquire()
        return self

    def __exit__(self, *exc):
        self.release()


# ---------------------------------------------------------------- AWS

class Res:
    def __init__(self, ok, data=None, err=''):
        self.ok, self.data, self.err = ok, data, err


class AWS:
    def __init__(self, cfg):
        self.cfg = cfg

    def call(self, *args, dry=False):
        cmd = ['aws', '--profile', self.cfg['profile'], '--region', self.cfg['region'], '--output', 'json', *args]
        if dry:
            cmd.append('--dry-run')
        p = subprocess.run(cmd, capture_output=True, text=True)
        err = (p.stderr.strip().splitlines() or [''])[-1]
        if dry:   # a dry run that would have succeeded fails with DryRunOperation
            return Res('DryRunOperation' in p.stderr, None, err)
        if p.returncode != 0:
            return Res(False, None, err)
        return Res(True, json.loads(p.stdout) if p.stdout.strip() else {}, '')

    def __call__(self, *args):
        r = self.call(*args)
        if not r.ok:
            raise RuntimeError(f'aws {" ".join(args[:2])} failed: {r.err}')
        return r.data

    def check_account(self):
        acct = self('sts', 'get-caller-identity')['Account']
        if acct != self.cfg['account']:
            die(f'the AWS credentials are for account {acct}, not {self.cfg["account"]}')

    def tag_filters(self):
        return tag_filters(self.cfg['tags'])

    @staticmethod
    def _instances(r):
        return [i for res in r.get('Reservations', []) for i in res['Instances']]

    @staticmethod
    def _view(i):
        tags = {t['Key']: t['Value'] for t in i.get('Tags', [])}
        price, dl = tags.get('burst:max-price'), tags.get('burst:deadline')
        return {'instance': i['InstanceId'], 'type': i['InstanceType'], 'state': i['State']['Name'],
                'ip': i.get('PublicIpAddress'), 'launch': parse_time(i['LaunchTime']),
                'maxPrice': float(price) if price else None, 'deadline': parse_time(dl) if dl else None,
                'volumeGb': int(tags['burst:volume-gb']) if tags.get('burst:volume-gb') else None,
                'ledgerId': tags.get('burst:ledger-id')}

    def live_instances(self):
        r = self('ec2', 'describe-instances', '--filters', *self.tag_filters(),
                 'Name=instance-state-name,Values=' + ','.join(LIVE_STATES))
        return [self._view(i) for i in self._instances(r)]

    def find_by_token(self, token):
        r = self('ec2', 'describe-instances', '--filters', f'Name=client-token,Values={token}')
        return [self._view(i) for i in self._instances(r)]

    def state_by_id(self, iid):
        """(the instance's state or 'notfound', when it ended if EC2 says so, else None)."""
        r = self.call('ec2', 'describe-instances', '--instance-ids', iid)
        if not r.ok:
            if 'InvalidInstanceID.NotFound' in r.err:
                return 'notfound', None
            raise RuntimeError(f'aws ec2 describe-instances {iid} failed: {r.err}')
        inst = self._instances(r.data)
        if not inst:
            return 'notfound', None
        return inst[0]['State']['Name'], transition_time(inst[0].get('StateTransitionReason', ''))

    def describe(self, iid):
        return self._instances(self('ec2', 'describe-instances', '--instance-ids', iid))[0]

    def terminate(self, iids):
        return self.call('ec2', 'terminate-instances', '--instance-ids', *iids).ok

    def spot_prices(self, types):
        r = self('ec2', 'describe-spot-price-history', '--instance-types', *types,
                 '--product-descriptions', 'Linux/UNIX',
                 '--start-time', now().strftime('%Y-%m-%dT%H:%M:%S'))
        latest = {}
        for p in r['SpotPriceHistory']:
            k = (p['InstanceType'], p['AvailabilityZone'])
            if k not in latest or p['Timestamp'] > latest[k]['Timestamp']:
                latest[k] = p
        return {k: float(v['SpotPrice']) for k, v in latest.items()}

    def network(self, rec=None):
        """The burst network the identity record names: its VPC, its recorded subnets by zone and
        its recorded security group. None while the record names no VPC that EC2 still has."""
        rec = rec or load_record(self.cfg)
        vpc = recorded_vpc(self, self.cfg, rec)
        if vpc is None:
            return None
        ids = {x['id'] for x in rec['subnets'].values()}
        subs = self('ec2', 'describe-subnets', '--filters', f'Name=vpc-id,Values={vpc}')['Subnets']
        sg = [g for g in self('ec2', 'describe-security-groups', '--filters', f'Name=vpc-id,Values={vpc}',
                              f'Name=group-name,Values={rec["sgName"]}')['SecurityGroups']
              if g['GroupId'] == rec.get('sg')]
        return {'vpc': vpc, 'subnets': {s['AvailabilityZone']: s['SubnetId'] for s in subs if s['SubnetId'] in ids},
                'sg': sg[0] if sg else None}


def tag_filters(tags):
    return [f'Name=tag:{k},Values={v}' for k, v in tags.items()]


def has_tags(res, want):
    tags = {t['Key']: t['Value'] for t in res.get('Tags', [])}
    return all(tags.get(k) == v for k, v in want.items())


# ---------------------------------------------------------------- the network's identity record

def record_path(cfg):
    return os.path.join(cfg['stateDir'], 'network.json')


def load_record(cfg):
    """The identity record of the burst network setup created, else None."""
    try:
        with open(record_path(cfg)) as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except ValueError:
        die(f'{record_path(cfg)} is not JSON; tell the user, since teardown deletes only what it names', 1)


def new_record(cfg):
    return {'account': cfg['account'], 'region': cfg['region'], 'nonce': uuid.uuid4().hex,
            'cidr': cfg['vpcCidr'], 'sgName': cfg['tags']['purpose'], 'vpc': None, 'igw': None,
            'routeTable': None, 'subnets': {}, 'sg': None}


def save_record(cfg, rec):
    os.makedirs(cfg['stateDir'], mode=0o700, exist_ok=True)
    tmp = record_path(cfg) + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(rec, f, sort_keys=True, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, record_path(cfg))


def net_tags(cfg, rec):
    """The tags every network resource carries: the burst tags and the record's nonce."""
    return dict(cfg['tags'], **{NONCE_TAG: rec['nonce']})


def other_place(cfg, rec):
    """Why the record can't be acted on here: it names another account or region. Else None."""
    if (rec['account'], rec['region']) != (cfg['account'], cfg['region']):
        return (f'the identity record {record_path(cfg)} is for account {rec["account"]} in {rec["region"]}, '
                f'not {cfg["account"]} in {cfg["region"]}')
    return None


def recorded_vpc(aws, cfg, rec):
    """The record's VPC id while EC2 still has it with the record's tags, else None."""
    if not rec or not rec.get('vpc'):
        return None
    found = aws('ec2', 'describe-vpcs', '--filters', *tag_filters(net_tags(cfg, rec)))['Vpcs']
    return rec['vpc'] if any(v['VpcId'] == rec['vpc'] for v in found) else None


def burst_tagged(cfg, aws):
    """([VPC], [internet gateway]) carrying every burst tag, whatever their nonce; never the default
    VPC."""
    vpcs = [v for v in aws('ec2', 'describe-vpcs', '--filters', *tag_filters(cfg['tags']))['Vpcs']
            if has_tags(v, cfg['tags']) and not v.get('IsDefault')]
    igws = [g for g in aws('ec2', 'describe-internet-gateways', '--filters', *tag_filters(cfg['tags']))['InternetGateways']
            if has_tags(g, cfg['tags'])]
    return vpcs, igws


def transition_time(reason):
    """The time in a StateTransitionReason such as "User initiated (2026-10-24 12:00:00 GMT)"."""
    m = re.search(r'\((\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) GMT\)', reason or '')
    return dt.datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=UTC) if m else None


def my_ip():
    with urllib.request.urlopen('https://checkip.amazonaws.com', timeout=10) as r:
        ip = r.read().decode().strip()
    parts = ip.split('.')
    if len(parts) != 4 or not all(p.isdigit() and 0 <= int(p) < 256 for p in parts):
        die(f'checkip.amazonaws.com returned {ip!r}, not an IPv4 address')
    return ip


def ingress_changes(perms, ip):
    """(the rules to revoke, whether the one wanted rule is present): every ingress rule but
    tcp 22-22 from ip/32 goes, IPv6, prefix lists and group pairs included."""
    want = f'{ip}/32'
    revoke, have = [], False
    for p in perms:
        exact = p.get('IpProtocol') == 'tcp' and p.get('FromPort') == 22 and p.get('ToPort') == 22
        for r in p.get('IpRanges', []):
            if exact and r['CidrIp'] == want and not have:
                have = True
            else:
                revoke.append({**_ports(p), 'IpRanges': [{'CidrIp': r['CidrIp']}]})
        for r in p.get('Ipv6Ranges', []):
            revoke.append({**_ports(p), 'Ipv6Ranges': [{'CidrIpv6': r['CidrIpv6']}]})
        for r in p.get('PrefixListIds', []):
            revoke.append({**_ports(p), 'PrefixListIds': [{'PrefixListId': r['PrefixListId']}]})
        for r in p.get('UserIdGroupPairs', []):
            revoke.append({**_ports(p), 'UserIdGroupPairs': [{'GroupId': r['GroupId']}]})
    return revoke, have


def _ports(p):
    out = {'IpProtocol': p['IpProtocol']}
    if 'FromPort' in p:
        out['FromPort'], out['ToPort'] = p['FromPort'], p['ToPort']
    return out


def ensure_ingress(aws, sg, ip):
    revoke, have = ingress_changes(sg.get('IpPermissions', []), ip)
    if revoke:
        aws('ec2', 'revoke-security-group-ingress', '--group-id', sg['GroupId'],
            '--ip-permissions', json.dumps(revoke))
    if not have:
        aws('ec2', 'authorize-security-group-ingress', '--group-id', sg['GroupId'],
            '--protocol', 'tcp', '--port', '22', '--cidr', f'{ip}/32')


# ---------------------------------------------------------------- the instance

def nft_rules(cfg):
    """The job user may not reach the metadata service (where the user-data, with the host key,
    can be read), and its outbound traffic stops at jobEgressGb."""
    u = cfg['jobUser']
    quota = int(cfg['jobEgressGb'] * 1e9)
    return (f'table inet burst {{\n  chain out {{\n    type filter hook output priority 0; policy accept;\n'
            f'    meta skuid "{u}" ip daddr 169.254.169.254 reject\n'
            f'    meta skuid "{u}" ip6 daddr fd00:ec2::254 reject\n'
            f'    meta skuid "{u}" oif "lo" accept\n'
            f'    meta skuid "{u}" quota over {quota} bytes reject\n  }}\n}}\n')


def user_data(cfg, deadline, host_private, host_public, login_public):
    """cloud-config: our host key (so the first connection is verified), the run's login key, the
    job user without sudo and with its network limited, and the deadline: a file, a check at every
    boot, and a timer every minute. The timer's check also powers off past IDLE_FILE, which `run`
    writes when it keeps the instance for a restart."""
    epoch = int(deadline.timestamp())
    key = '\n'.join('    ' + line for line in host_private.strip().splitlines())
    check = ('#!/bin/bash\nn=$(date +%s)\n[ "$n" -lt "$(cat /etc/burst-deadline)" ] || '
             '/usr/bin/systemctl poweroff --no-block\n'
             f'[ ! -f {IDLE_FILE} ] || [ "$n" -lt "$(cat {IDLE_FILE})" ] || /usr/bin/systemctl poweroff --no-block\n')
    return f'''#cloud-config
ssh_deletekeys: true
ssh_genkeytypes: []
ssh_keys:
  ed25519_private: |
{key}
  ed25519_public: {host_public.strip()}
ssh_authorized_keys:
  - {login_public.strip()}
users:
  - default
  - name: {cfg["jobUser"]}
    shell: /bin/bash
    lock_passwd: true
bootcmd:
  - [sh, -c, 'test ! -f /etc/burst-deadline || [ "$(date +%s)" -lt "$(cat /etc/burst-deadline)" ] || poweroff']
write_files:
  - path: /etc/burst-deadline
    permissions: '0644'
    content: "{epoch}\\n"
  - path: /usr/local/sbin/burst-deadline-check
    permissions: '0755'
    content: {json.dumps(check)}
  - path: /etc/systemd/system/burst-deadline.service
    content: "[Unit]\\nDescription=Power off at the burst deadline\\n[Service]\\nType=oneshot\\nExecStart=/usr/local/sbin/burst-deadline-check\\n"
  - path: /etc/burst.nft
    permissions: '0644'
    content: {json.dumps(nft_rules(cfg))}
  - path: /etc/systemd/system/burst-deadline.timer
    content: "[Unit]\\nDescription=Check the burst deadline every minute\\n[Timer]\\nOnBootSec=15s\\nOnUnitActiveSec=60s\\nAccuracySec=5s\\n[Install]\\nWantedBy=timers.target\\n"
runcmd:
  - [systemctl, daemon-reload]
  - [systemctl, enable, --now, burst-deadline.timer]
  - [sh, -c, {json.dumps(NFT_INSTALL)}]
  - [nft, -f, /etc/burst.nft]
'''


def instance_installs(cfg):
    """The exact install commands every instance runs: nftables as root at first boot, for the job
    user's network limits, then config.json's bootstrap over SSH."""
    return [NFT_INSTALL] + ([cfg['bootstrap']] if cfg.get('bootstrap') else [])


def approvals_path(cfg):
    return os.path.join(cfg['stateDir'], 'installs-approved.json')


def install_approval(cfg):
    """The user's approval, {by, at, installs}, holding the exact install commands they approved;
    else None."""
    try:
        with open(approvals_path(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def write_approval(cfg, approval):
    os.makedirs(cfg['stateDir'], mode=0o700, exist_ok=True)
    with open(approvals_path(cfg) + '.tmp', 'w') as f:
        json.dump(approval, f, indent=1)
    os.replace(approvals_path(cfg) + '.tmp', approvals_path(cfg))


def approval_for(cfg):
    """The user's approval while it holds exactly the installs this config runs, else None. One
    approval covers every run until the commands change."""
    a = install_approval(cfg)
    return a if a and a.get('installs') == instance_installs(cfg) else None


def installs_text(cfg):
    return '; '.join(f'`{c}`' for c in instance_installs(cfg))


def run_instances_args(cfg, e, subnet, sg_id, udata):
    tags = dict(cfg['tags'], Name=cfg['tags']['purpose'])
    tags.update({'burst:max-price': f'{e["maxPrice"]:.4f}', 'burst:deadline': e['deadline'],
                 'burst:ledger-id': e['id'], 'burst:volume-gb': str(e['volumeGb'])})
    tagl = [{'Key': k, 'Value': v} for k, v in tags.items()]
    return ['ec2', 'run-instances', '--client-token', e['id'], '--image-id', cfg['image'],
            '--instance-type', e['type'], '--count', '1',
            '--network-interfaces', json.dumps([{'DeviceIndex': 0, 'SubnetId': subnet, 'Groups': [sg_id],
                                                 'AssociatePublicIpAddress': True, 'DeleteOnTermination': True}]),
            '--block-device-mappings', json.dumps([{'DeviceName': cfg['rootDevice'], 'Ebs': {
                'VolumeSize': e['volumeGb'], 'VolumeType': 'gp3', 'DeleteOnTermination': True}}]),
            '--instance-initiated-shutdown-behavior', 'terminate',
            '--instance-market-options', json.dumps({'MarketType': 'spot', 'SpotOptions': {
                'MaxPrice': f'{e["maxPrice"]:.4f}', 'SpotInstanceType': 'one-time',
                'InstanceInterruptionBehavior': 'terminate'}}),
            '--metadata-options', 'HttpTokens=required,HttpEndpoint=enabled',
            '--user-data', udata,
            '--tag-specifications', json.dumps([{'ResourceType': 'instance', 'Tags': tagl},
                                                {'ResourceType': 'volume', 'Tags': tagl}])]


# Errors with which EC2 creates no instance: the launch failed, and nothing can be running.
DEFINITE = ('InsufficientInstanceCapacity', 'SpotMaxPriceTooLow', 'MaxSpotInstanceCountExceeded',
            'InstanceLimitExceeded', 'VcpuLimitExceeded', 'InvalidParameterValue', 'InvalidParameterCombination',
            'Unsupported', 'UnauthorizedOperation', 'InvalidAMIID', 'InvalidSubnetID', 'InvalidGroup')


def launch(aws, args, token, attempts=3, pause=5):
    """(instance id or None, the last error, whether that error shows nothing was created).
    run-instances is retried with the same client token, which EC2 treats as one request. A
    definite error stops at once. After the last other failure the token is looked up, since EC2
    may have accepted a request whose response was lost."""
    err = ''
    for n in range(attempts):
        r = aws.call(*args)
        if r.ok:
            return r.data['Instances'][0]['InstanceId'], '', False
        err = r.err
        if any(code in err for code in DEFINITE):
            return None, err, True
        time.sleep(pause)
    with contextlib.suppress(RuntimeError):
        found = aws.find_by_token(token)
        if found:
            return found[0]['instance'], err, False
    return None, err, False


# ---------------------------------------------------------------- the AWS-side deadline

def schedule_name(cfg, iid):
    return f'{cfg["tags"]["purpose"]}-{iid}'


def schedule_args(cfg, iid, deadline):
    """create-schedule: a one-time EventBridge Scheduler schedule in scheduleGroup that terminates iid
    at its deadline, run as schedulerRole, which deletes itself once it has fired."""
    return ['scheduler', 'create-schedule', '--name', schedule_name(cfg, iid), '--group-name', cfg['scheduleGroup'],
            '--schedule-expression', f'at({deadline.astimezone(UTC):%Y-%m-%dT%H:%M:%S})',
            '--schedule-expression-timezone', 'UTC', '--flexible-time-window', json.dumps({'Mode': 'OFF'}),
            '--action-after-completion', 'DELETE', '--description', f'{PROG}: terminate {iid} at its deadline',
            '--target', json.dumps({'Arn': SCHEDULE_TARGET, 'RoleArn': cfg['schedulerRole'],
                                    'Input': json.dumps({'InstanceIds': [iid]})})]


def schedule_end(cfg, aws, ledger, lid, iid, deadline, attempts=3, pause=5):
    """Make sure the schedule that terminates iid at its deadline exists, and record it. One that
    exists already (ConflictException) counts. RuntimeError when none exists after the retries."""
    err = ''
    for n in range(attempts):
        r = aws.call(*schedule_args(cfg, iid, deadline))
        if r.ok or 'ConflictException' in r.err:
            event = {'event': 'scheduled', 'id': lid, 'name': schedule_name(cfg, iid)}
            if ledger.held:      # reconcile's caller holds the lock already
                ledger.append(event)
            else:
                with ledger.locked():
                    ledger.append(event)
            return
        err = r.err
        if n + 1 < attempts:
            time.sleep(pause)
    raise RuntimeError(f'create-schedule failed for {iid} ({err}), so it has no AWS-side deadline and `run` ends '
                       f'it. The schedule runs as {cfg["schedulerRole"]}, schedulerRole in config.json; tell the '
                       'user, with this error')


def unschedule(cfg, aws, e):
    """Delete the entry's schedule, if it has one. A failed delete is left alone: the schedule fires
    on an instance already gone, then deletes itself."""
    if e.get('schedule'):
        aws.call('scheduler', 'delete-schedule', '--name', e['schedule'], '--group-name', cfg['scheduleGroup'])


# ---------------------------------------------------------------- instances kept for a restart

def kept_dir(cfg, lid):
    """Where a kept instance's two key pairs wait for a restart."""
    return os.path.join(cfg['stateDir'], 'kept', lid)


def job_key(cfg, itype, kind):
    """What makes a restart the same job: its --kind, its instance type and the instance's install
    commands. --cmd, --setup, the uploads and --results may differ."""
    return hashlib.sha256(json.dumps([kind, itype, instance_installs(cfg)]).encode()).hexdigest()[:16]


def pid_alive(pid):
    if not pid:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def idle_since(e, alive=pid_alive):
    """When the entry's ready instance went idle: kept by `run`, or held by a `run` that has since
    exited. None while a run uses it, before it is ready, and once it is closed."""
    if e.get('end') or e.get('failed') or e.get('adopted') or not e.get('ready'):
        return None
    if e.get('parked'):
        return parse_time(e['parked'])
    if alive(e.get('pid')):
        return None
    return parse_time(e.get('claimed') or e['ready'])


def idle_end(cfg, e, alive=pid_alive):
    """When an idle instance ends for having waited idleLimitMinutes, else None."""
    since = idle_since(e, alive)
    return None if since is None else since + dt.timedelta(minutes=cfg['idleLimitMinutes'])


def idle_label(cfg, e):
    """How `status` and `ledger` name an idle instance: one a restart can claim has its key pairs."""
    if os.path.isfile(os.path.join(kept_dir(cfg, e['id']), 'login')):
        return f'kept for a restart of --kind {e.get("kind")!r}'
    return 'idle, its run gone without keeping it for a restart'


def kept_for(cfg, entries, key, need, at, alive=pid_alive):
    """[(entry, whether `need` is left before its deadline)]: the idle instances a restart with this
    job key may claim at `at`, latest deadline first. Each has its key pairs, and its idle limit more
    than REUSE_MARGIN away, so no reaper pass ends it mid-claim."""
    out = []
    for e in entries.values():
        end = idle_end(cfg, e, alive)
        if (end is None or e.get('jobKey') != key or end - REUSE_MARGIN <= at
                or not os.path.isfile(os.path.join(kept_dir(cfg, e['id']), 'login'))):
            continue
        out.append((e, parse_time(e['deadline']) - at >= need))
    return sorted(out, key=lambda x: x[0]['deadline'], reverse=True)


def claim_kept(cfg, aws, ledger, key, need):
    """(the kept entry this run has claimed, or None; [the matching kept instances with too little
    time left]). Under the ledger lock, after a reconcile, and only an instance EC2 shows running."""
    short = []
    with ledger.locked():
        problems = reconcile(cfg, aws, ledger, now())
        if problems:
            die('; '.join(problems), 1)
        at = now()
        for e, enough in kept_for(cfg, ledger.entries(), key, need, at):
            if aws.state_by_id(e['instance'])[0] != 'running':
                continue
            if not enough:
                short.append(e['instance'])
                continue
            ledger.append({'event': 'claimed', 'id': e['id'], 'at': ts(at), 'pid': os.getpid(),
                           'logGb': cfg['logCapMb'] / 1000})
            return ledger.entries()[e['id']], short
    return None, short


# ---------------------------------------------------------------- reconcile and terminate

def close_entry(cfg, aws, ledger, e, end, how):
    """Close the entry of an instance that is gone, delete its schedule and its kept key pairs."""
    ledger.append({'event': 'closed', 'id': e['id'], 'end': ts(end), 'how': how})
    unschedule(cfg, aws, e)
    shutil.rmtree(kept_dir(cfg, e['id']), ignore_errors=True)


def reconcile(cfg, aws, ledger, at):
    """Resolve the ledger against EC2, under the lock. An instance the ledger recorded launching that
    still lives without its deadline schedule gets one, as when run-instances' response was lost or
    `run` died before scheduling. Returns the problems that block a launch."""
    assert ledger.held
    problems = []
    for e in list(ledger.entries().values()):
        if e.get('end') or e.get('failed'):
            continue
        age = at - parse_time(e['start'])
        if not e.get('instance'):
            found = aws.find_by_token(e['id'])
            if found:
                ledger.append({'event': 'launched', 'id': e['id'], 'instance': found[0]['instance']})
                e = dict(e, instance=found[0]['instance'])
            else:
                if age > INTENT_GRACE:
                    ledger.append({'event': 'failed', 'id': e['id']})
                continue
        st, ended = aws.state_by_id(e['instance'])
        if st in GONE_STATES or (st == 'notfound' and age > VANISH_GRACE):
            close_entry(cfg, aws, ledger, e, end_of(at, parse_time(e['deadline']), ended), st)
        elif st in LIVE_STATES and not e.get('schedule') and not e.get('adopted'):
            try:
                schedule_end(cfg, aws, ledger, e['id'], e['instance'], parse_time(e['deadline']), attempts=1)
            except RuntimeError as err:
                say(f'{err}. Its own timer and the reaper still end it; the next reconcile tries again')
    known = {e.get('instance') for e in ledger.entries().values()}
    for inst in aws.live_instances():
        if inst['instance'] in known:
            continue
        a = untracked_charge(cfg, inst, at)
        if a is None:
            problems.append(f'{inst["instance"]} is tagged {cfg["tags"]} but lacks burst:max-price or '
                            f'burst:deadline, so its cost is unknown: tell the user, with the instance id')
            continue
        ledger.append(dict(a, event='adopted'))
    return problems


def terminate_and_close(cfg, aws, ledger, iids, attempts=3, pause=5):
    """Terminate, retrying; close each ledger entry only once describe-by-id shows it going."""
    for n in range(attempts):
        if aws.terminate(iids):
            break
        time.sleep(pause)
    else:
        say(f'COULD NOT TERMINATE {" ".join(iids)}. It still ends at its deadline, and the reaper ends it '
            'once that has passed; tell the user, with the instance ids.')
        return False
    with ledger.locked():
        by_inst = {e.get('instance'): e for e in ledger.entries().values() if not e.get('end')}
        for iid in iids:
            st, ended = aws.state_by_id(iid)
            if iid in by_inst and st in GONE_STATES:
                e = by_inst[iid]
                close_entry(cfg, aws, ledger, e, end_of(now(), parse_time(e['deadline']), ended), st)
    say(f'terminated {" ".join(iids)}')
    return True


def recorded_instances(entries):
    """The ids of the instances the ledger recorded launching. An instance adopted from its tags is
    counted against the cap but is not one of them."""
    return {e['instance'] for e in entries.values() if e.get('instance') and not e.get('adopted')}


def lost_launches(aws, entries):
    """The instances of unresolved launches, found by client token without writing the ledger: the
    ones a reconcile would record as launched."""
    return {f['instance'] for e in entries.values() if not (e.get('instance') or e.get('end') or e.get('failed'))
            for f in aws.find_by_token(e['id'])}


def reap_targets(cfg, entries, live, at, everything, alive=pid_alive):
    """The live instances to terminate, all of them ones the ledger recorded launching: with
    everything, each one; else those past their deadline or their idle limit, without a deadline
    tag, or closed."""
    ours = [i for i in live if i['instance'] in recorded_instances(entries)]
    if everything:
        return [i['instance'] for i in ours]
    closed = {e.get('instance') for e in entries.values() if e.get('end')}
    idle = set()
    for e in entries.values():
        end = idle_end(cfg, e, alive)
        if end is not None and at > end:
            idle.add(e['instance'])
    return [i['instance'] for i in ours
            if i['deadline'] is None or at > i['deadline'] + REAP_GRACE or i['instance'] in closed | idle]


# ---------------------------------------------------------------- uploads

def excluded(rel, patterns):
    return any(fnmatch.fnmatch(part, pat) for part in rel.split('/') for pat in patterns)


def upload_list(path, tracked_only, patterns):
    """The files under path to upload, relative to it."""
    if tracked_only:
        p = subprocess.run(['git', '-C', path, 'ls-files', '-z', '--cached'], capture_output=True)
        if p.returncode != 0:
            die(f'--up {path}: not in a git repository; --up-untracked uploads a directory that is '
                'not, everything in it but the excludes')
        files = [f for f in p.stdout.decode().split('\0') if f]
    else:
        files = []
        for root, dirs, names in os.walk(path):
            dirs[:] = [d for d in dirs if not excluded(d, patterns)]
            files += [os.path.relpath(os.path.join(root, n), path) for n in names]
    return sorted(f for f in files if not excluded(f, patterns) and os.path.isfile(os.path.join(path, f)))


def dest_of(spec, local):
    if ':' in spec:
        local, dest = spec.split(':', 1)
    else:
        dest = os.path.basename(os.path.abspath(local).rstrip('/'))
    if not dest or dest.startswith('/') or '..' in dest.split('/'):
        die(f'{spec}: the destination must be a path inside ~/job')
    return local, dest


# ---------------------------------------------------------------- SSH

class Box:
    def __init__(self, cfg, host, known_hosts, key):
        self.cfg, self.host, self.kh, self.key = cfg, host, known_hosts, key
        self.job = JOB.format(user=cfg['jobUser'])

    def ssh(self):
        return ['ssh', '-i', self.key, '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
                '-o', f'UserKnownHostsFile={self.kh}', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ServerAliveInterval=15', '-o', 'ServerAliveCountMax=4', '-o', 'ConnectTimeout=10',
                f'{self.cfg["sshUser"]}@{self.host}']

    def run(self, script, stdin=None, capture=False, check=True):
        p = subprocess.run(self.ssh() + [script], input=stdin, capture_output=capture)
        if check and p.returncode != 0:
            raise RuntimeError(f'remote command exited {p.returncode}: {script[:120]}')
        return p

    def as_job(self, script):
        return f'sudo -u {self.cfg["jobUser"]} -H bash -c {shlex.quote(script)}'


def wait_ssh(box, deadline):
    while now() < deadline:
        if box.run('true', capture=True, check=False).returncode == 0:
            return
        time.sleep(5)
    raise RuntimeError(f'no SSH to {box.host} before {deadline:%H:%M}Z')


def upload(box, local, dest, files):
    with tempfile.NamedTemporaryFile('wb', delete=False) as f:
        f.write(b'\0'.join(x.encode() for x in files) + b'\0')
        listfile = f.name
    try:
        tar = subprocess.Popen(['tar', '-czf', '-', '-C', local, '--null', '-T', listfile], stdout=subprocess.PIPE)
        d = shlex.quote(f'{box.job}/{dest}')
        p = subprocess.run(box.ssh() + [box.as_job(f'mkdir -p {d} && tar -xzf - -C {d}')], stdin=tar.stdout)
        tar.stdout.close()
        if tar.wait() != 0 or p.returncode != 0:
            raise RuntimeError(f'upload of {local} failed')
    finally:
        os.remove(listfile)


def job_script(job, setup, cmd):
    """The job's script: the setup, then the command, timed from the end of the setup, so the
    recorded job time leaves the setup in the overhead. A failed setup records its exit and 0 s."""
    setup_line = f'bash -c {shlex.quote(setup)} >> .burst/log 2>&1\n' if setup else 'true\n'
    return (f'#!/bin/bash\ncd {job} || exit 1\n{setup_line}rc=$?\nsecs=0\n'
            f'if [ $rc -eq 0 ]; then start=$(date +%s); bash -c {shlex.quote(cmd)} >> .burst/log 2>&1; rc=$?; '
            'secs=$(( $(date +%s) - start )); fi\n'
            'echo "$rc $secs" > .burst/exit.tmp && mv .burst/exit.tmp .burst/exit\n')


def start_job(box, setup, cmd):
    script = job_script(box.job, setup, cmd)
    box.run(box.as_job(f'mkdir -p {box.job}/.burst && cat > {box.job}/.burst/run.sh'), stdin=script.encode())
    u = box.cfg['jobUser']
    box.run(f'sudo systemd-run --unit=burst-job --uid={u} --gid={u} --working-directory={box.job} '
            f'--setenv=HOME=/home/{u} --setenv=VIRTUAL_ENV=/home/{u}/.venv '
            f'--setenv=PATH=/home/{u}/.venv/bin:/home/{u}/.local/bin:/usr/local/bin:/usr/bin:/bin '
            f'/bin/bash {box.job}/.burst/run.sh')


def poll_job(box, until, alive, reingress, every=5, fail_limit=3):
    """(exit code, seconds) once the detached job has finished. Each cycle first asks EC2 whether
    the instance still runs (`alive` raises if not). SSH failures are retried until `until`; after
    fail_limit in a row, `reingress` points the security group at this machine's address again.
    The log is copied to stderr as it grows, up to logCapMb."""
    offset, fails, cap = 1, 0, box.cfg['logCapMb'] * 1_000_000
    while now() < until:
        alive()
        tail = (f'sudo tail -c +{offset} {box.job}/.burst/log 2>/dev/null | head -c {cap - offset + 1}'
                if offset <= cap else 'true')
        p = box.run(f'sudo cat {box.job}/.burst/exit 2>/dev/null; echo ---; {tail}', capture=True, check=False)
        if p.returncode == 0:
            fails = 0
            head, _, log = p.stdout.partition(b'---\n')
            if log:
                sys.stderr.buffer.write(log)
                sys.stderr.flush()
                offset += len(log)
                if offset > cap:
                    say(f'the log passed {box.cfg["logCapMb"]} MB; the rest stays on the instance')
            parts = head.decode().split()
            if len(parts) == 2:
                return int(parts[0]), int(parts[1])
        else:
            fails += 1
            if fails >= fail_limit:
                reingress()
                fails = 0
        time.sleep(every)
    raise RuntimeError('the job had not finished by the instance deadline')


def instance_alive(aws, iid):
    def check():
        st, ended = aws.state_by_id(iid)
        if st not in ('pending', 'running'):
            raise RuntimeError(f'{iid} is {st}' + (f' since {ts(ended)}' if ended else '')
                               + ': a spot interruption or an outside termination ended the job')
    return check


def reingress_fn(aws):
    def again():
        net = aws.network()
        ensure_ingress(aws, net['sg'], my_ip())
    return again


def results_size_gb(box, rpath):
    p = box.run(f'sudo du -sb {shlex.quote(box.job + "/" + rpath)} | cut -f1', capture=True)
    return int(p.stdout.decode().strip() or 0) / 1e9


def download(box, rpath, local):
    os.makedirs(local, exist_ok=True)
    src = shlex.quote(f'{box.job}/{rpath}')
    ssh = subprocess.Popen(box.ssh() + [f'sudo tar -czf - -C {src} .'], stdout=subprocess.PIPE)
    p = subprocess.run(['tar', '-xzf', '-', '-C', local], stdin=ssh.stdout)
    ssh.stdout.close()
    if ssh.wait() != 0 or p.returncode != 0:
        raise RuntimeError(f'download of {rpath} failed')


def keypair(dirpath, name):
    """A new ed25519 key pair in dirpath, the private key at dirpath/name: (private, public)."""
    k = os.path.join(dirpath, name)
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-C', PROG, '-f', k], check=True)
    with open(k) as a, open(k + '.pub') as b:
        return a.read(), b.read()


# ---------------------------------------------------------------- run

def plan(cfg, aws, o, net):
    """[(zone, spot price, max price)] for the type, cheapest first; a launch tries them in order."""
    itype = o.type or cfg['defaultType']
    prices = aws.spot_prices([itype])
    zones = sorted((p, z) for (t, z), p in prices.items() if t == itype and z in net['subnets'])
    if not zones:
        die(f'no spot price for {itype} in a zone with a burst subnet')
    out = []
    for price, zone in zones:
        max_price = o.max_price or round(price * cfg['maxPriceFactor'], 4)
        if max_price >= price:
            out.append((zone, price, max_price))
    if not out:
        die(f'--max-price {o.max_price} is below the spot price for {itype} in every zone')
    return itype, out


def cmd_run(cfg, o):
    o.hours_given = o.hours is not None
    if o.hours is None:
        o.hours = default_hours(cfg, Ledger(cfg['stateDir']).entries(), o.est_minutes, o.est_setup_minutes)
    if not 0 < o.hours <= cfg['maxHours']:
        die(f'--hours must be above 0 and at most {cfg["maxHours"]}')
    ups = []
    for spec, tracked in [(u, True) for u in o.up or []] + [(u, False) for u in o.up_untracked or []]:
        local, dest = dest_of(spec, spec)
        if not os.path.isdir(local):
            die(f'{spec}: not a directory')
        ups.append((local, dest, upload_list(local, tracked, cfg['excludes'])))
    if not ups:
        die('give at least one --up or --up-untracked')
    if o.results:
        rpath = o.results.split(':', 1)[0]
        if os.path.splitext(rpath.rstrip('/'))[1]:
            die(f'--results {rpath}: it must be a directory under ~/job, and a name with an extension '
                'reads as a file; put the file in a directory and give that')
    lock = None if o.dry_run else StateLock(cfg)
    if lock:
        lock.acquire()
    try:
        run_locked(cfg, o, ups, lock)
    finally:
        if lock:
            lock.release()


def run_locked(cfg, o, ups, lock):
    """cmd_run from the burst-mode check on, entered holding the state lock (none for a dry run),
    which it releases once it has launched an instance or claimed a kept one."""
    mode = burst_mode(cfg)
    if not mode and not o.dry_run:
        die(f'burst mode is off: the job waits, and the coordinator may ask the user to turn it on with '
            f'`{PROG} on`', 1)
    if mode and expired(cfg, mode, Ledger(cfg['stateDir']).entries(), now()):
        msg = (f'burst mode expired after {cfg["idleExpiryHours"]:g} h with no run: the job waits, and the '
               f'coordinator may ask the user to turn it on again with `{PROG} on`')
        if not o.dry_run:
            die(msg, 1)
        say(msg)
        mode = None
    small_task_check(cfg, Ledger(cfg['stateDir']).entries(), o.est_minutes, o.est_setup_minutes, o.dry_run)
    approved = approval_for(cfg) is not None
    if not approved:
        changed = ' The commands changed since the user last approved them.' if install_approval(cfg) else ''
        msg = (f'the instance\'s installs wait for the user\'s approval, which burst mode does not give.{changed} '
               f'Put these exact commands to the user: {installs_text(cfg)}. Once they approve, '
               f'`{PROG} approve-installs --by NAME` records it for every run until the commands change')
        if not o.dry_run:
            die(msg, 1)
        say(msg)
    aws = AWS(cfg)
    aws.check_account()
    if not o.dry_run:
        say(setup_network(cfg, aws))
    net = aws.network()
    if net is None:
        net = stand_in_network(aws)
    ledger = Ledger(cfg['stateDir'])
    key = job_key(cfg, o.type or cfg['defaultType'], o.kind)
    need = (dt.timedelta(hours=o.hours) if o.hours_given
            else dt.timedelta(minutes=2 * o.est_minutes + o.est_setup_minutes))
    if o.dry_run:
        kept = [e for e, enough in kept_for(cfg, ledger.entries(), key, need, now()) if enough]
        if kept:
            say(f'a real run would reuse {kept[0]["instance"]}, kept for a restart of this job, if EC2 shows it running')
    else:
        kept, short = claim_kept(cfg, aws, ledger, key, need)
        if short:
            say(f'ending {" ".join(short)}, kept for this job but with under {need.total_seconds() / 60:.0f} min '
                f'({"--hours" if o.hours_given else "2M + S"}) before its deadline; launching a new instance')
            terminate_and_close(cfg, aws, ledger, short)
        if kept:
            lock.release()
            run_on(cfg, o, ups, aws, ledger, kept=kept)
    itype, zones = plan(cfg, aws, o, net)
    allowance = cfg['egressAllowanceGb'] if o.results_gb is None else o.results_gb
    zone, price, max_price = zones[0]
    entry = new_entry(cfg, 'plan', itype, zone, price, max_price, o.hours, now(), allowance)
    cost = charge(cfg, entry, parse_time(entry['start']))
    say(f'{itype} in {zone}: spot {price}/h, max {max_price}/h, for {o.hours} h, charged ${cost:.2f}; uploads '
        + ', '.join(f'{d} ({len(f)} files)' for _, d, f in ups))

    if o.dry_run:
        entry['estMinutes'], entry['estSetupMinutes'] = o.est_minutes, o.est_setup_minutes
        return dry_run(cfg, aws, net, entry, cost, mode, approved)
    run_on(cfg, o, ups, aws, ledger, launch=(net, itype, zones, allowance, key), lock=lock)


def run_on(cfg, o, ups, aws, ledger, kept=None, launch=None, lock=None):
    """The run from its launch, or from its claim of a kept instance, to its end. A job that exits 0
    ends the instance, and so does any end before the instance is ready, which for a kept one is
    before its ~/job is wiped; any other end keeps a ready instance for a restart. Exits with the
    job's code, 130 on a signal, else 1."""
    work = kept_dir(cfg, kept['id']) if kept else tempfile.mkdtemp(prefix='burst-', dir=cfg['stateDir'])
    iid, lid = (kept['instance'], kept['id']) if kept else (None, None)
    box, ready, deadline = None, False, None
    got = {}   # launch_in_some_zone records the instance here before signals are let through

    def on_signal(signum, frame):
        raise Stop(signal.Signals(signum).name)
    for s_ in STOP_SIGNALS:
        signal.signal(s_, on_signal)
    rc = 1
    try:
        if kept:
            deadline = parse_time(kept['deadline'])
            say(f'reusing {iid}, kept for a restart of this job; it still ends itself by {kept["deadline"]}')
            schedule_end(cfg, aws, ledger, lid, iid, deadline)
            box = box_for(cfg, aws, iid, work)
            reclaim(box, kept.get('keptResults'))
            with ledger.locked():      # the next restart's wipe keeps this run's --results
                ledger.append({'event': 'ready', 'id': lid, 'at': ts(now()), 'results': kept_results(o.results)})
            ready = True
        else:
            net, itype, zones, allowance, key = launch
            priv, pub = keypair(work, 'hostkey')
            login = keypair(work, 'login')[1]
            ip = my_ip()
            try:
                entry, err = launch_in_some_zone(cfg, aws, ledger, net, itype, zones, o.hours, allowance, ip, priv, pub,
                                                 got, {'kind': o.kind, 'cmd': o.cmd[:200], 'jobKey': key,
                                                       'pid': os.getpid()}, login)
            finally:
                iid = got.get('iid')
                lock.release()
            if err:
                raise RuntimeError(f'run-instances reported failure ({err}), but {iid} exists: ending it')
            lid = entry['id']
            deadline = parse_time(entry['deadline'])
            say(f'launched {iid} in {entry["zone"]}; it ends itself by {entry["deadline"]}')
            schedule_end(cfg, aws, ledger, lid, iid, deadline)
            aws('ec2', 'wait', 'instance-running', '--instance-ids', iid)
            say('running; waiting for SSH')
            box = box_for(cfg, aws, iid, work)
            wait_ssh(box, min(deadline, now() + dt.timedelta(minutes=10)))
            # SSH answers before cloud-init has created the job user and its network limits.
            ci = box.run('cloud-init status --wait --long 2>&1 | tail -5', capture=True, check=False)
            if box.run('sudo nft list table inet burst', capture=True, check=False).returncode != 0:
                raise RuntimeError('the job user\'s network limits are not in place on the instance; nothing ran. '
                                   'cloud-init: ' + ci.stdout.decode(errors='replace').strip().replace('\n', ' | '))
            say('SSH up; bootstrapping')
            if cfg.get('bootstrap'):
                box.run(cfg['bootstrap'])
            with ledger.locked():
                ledger.append({'event': 'ready', 'id': lid, 'at': ts(now()), 'results': kept_results(o.results)})
            ready = True
            say('bootstrap done; uploading')
        for local, dest, files in ups:
            upload(box, local, dest, files)
        say('upload done; starting the job (setup, then the command)')
        start_job(box, o.setup, o.cmd)
        rc, seconds = poll_job(box, deadline, instance_alive(aws, iid), reingress_fn(aws))
        with ledger.locked():
            ledger.append({'event': 'job', 'id': lid, 'exit': rc, 'seconds': seconds})
        say(f'the job exited {rc} after {seconds} s')
        if o.results:
            fetch_results(cfg, ledger, box, lid, o.results, iid)
    except Stop as e:
        say(f'stopped by {e}')
        rc = 130
    except RuntimeError as e:
        say(str(e))
        rc = rc or 1
    finally:
        for s_ in STOP_SIGNALS:
            signal.signal(s_, signal.SIG_IGN)
        if iid and ready and rc != 0 and keepable(aws, iid, deadline):
            park(cfg, o, ledger, box, lid, iid, work, deadline)
        else:
            if iid:
                terminate_and_close(cfg, aws, ledger, [iid])
                if lid:
                    record_timing(ledger, lid, o.est_minutes)
            shutil.rmtree(work, ignore_errors=True)
    sys.exit(rc)


def keepable(aws, iid, deadline):
    """Whether a ready instance is worth keeping for a restart: EC2 shows it running, and its
    deadline is more than REUSE_MARGIN away."""
    try:
        return deadline - now() > REUSE_MARGIN and aws.state_by_id(iid)[0] == 'running'
    except RuntimeError:
        return False


def park(cfg, o, ledger, box, lid, iid, work, deadline):
    """Keep a ready instance for a restart: its job stopped, its idle limit set on the instance, its
    key pairs in kept/<lid>, and `parked` in the ledger. Without SSH the instance keeps whatever job
    still runs, and the reaper ends it at the idle limit."""
    at = now()
    end = min(deadline, at + dt.timedelta(minutes=cfg['idleLimitMinutes']))
    p = box.run(f'echo {int(end.timestamp())} | sudo tee {IDLE_FILE} >/dev/null && '
                '{ sudo systemctl stop burst-job; sudo systemctl reset-failed burst-job; } 2>/dev/null; true',
                capture=True, check=False)
    if p.returncode != 0:
        say(f'could not reach {iid} to stop the job and set its idle limit; the reaper ends it at that limit')
    if work != kept_dir(cfg, lid):
        os.makedirs(os.path.dirname(kept_dir(cfg, lid)), mode=0o700, exist_ok=True)
        os.replace(work, kept_dir(cfg, lid))
    with ledger.locked():
        ledger.append({'event': 'parked', 'id': lid, 'at': ts(at)})
    say(f'kept {iid} until {end:%H:%M}Z for a restart: the same --kind ({o.kind}), instance type and install '
        f'commands at launch (dnf + bootstrap) reuse it. `{PROG} off` ends it now')


def box_for(cfg, aws, iid, work):
    """A Box for the instance that trusts only the host key its launch generated."""
    host = aws.describe(iid)['PublicIpAddress']
    with open(os.path.join(work, 'hostkey.pub')) as f:
        pub = f.read()
    kh = os.path.join(work, 'known_hosts')
    with open(kh, 'w') as f:
        f.write(f'{host} {" ".join(pub.split()[:2])}\n')
    return Box(cfg, host, kh, os.path.join(work, 'login'))


def kept_results(spec):
    """The --results directory, relative to ~/job, that a restart's wipe keeps. None for none, for a
    path that leaves ~/job, names it whole or lies in .burst (which stays anyway), and for one with a
    character find's -path would read as a pattern."""
    rpath = os.path.normpath(spec.split(':', 1)[0]) if spec else '.'
    if (rpath in ('.', '..', '.burst') or rpath.startswith(('/', '../', '.burst/'))
            or any(c in rpath for c in '*?[\\')):
        return None
    return rpath


def wipe_script(job, keep=None):
    """Empties ~/job in place, run as the job user, leaving .burst and keep, the --results directory
    of the instance's last run to get past its wipe or bootstrap, with the directories above it. Each
    directory is made writable first, so one the job made read-only or unreadable goes too. Neither
    find nor rm follows a symlink, so keep is left only as a directory reached through none. Exits
    non-zero when anything else is left."""
    skip = r'\( -path ./.burst' + (f' -o -path {shlex.quote("./" + keep)} -type d' if keep else '') + r' \) -prune'
    keeps = ' ! -path ./.burst ! -path "./.burst/*"' + (
        f' ! -path {shlex.quote("./" + keep)} ! -path {shlex.quote("./" + keep + "/*")}' if keep else '')
    return (f'cd {job} && find . -mindepth 1 -path ./.burst -prune -o -type d -exec chmod u+rwx {{}} \\; && '
            f'find . -mindepth 1 {skip} -o ! -type d -exec rm -f -- {{}} + && '
            f'find . -mindepth 1 -depth -type d{keeps} -empty -delete && '
            f'[ -z "$(find . -mindepth 1 {skip} -o ! -type d -print)" ]')


def reclaim(box, keep=None):
    """Ready a kept instance for this run: no idle limit, no job left running, no earlier exit record,
    and ~/job empty but .burst, where the last log stays as .burst/log.prev, and keep, the --results
    directory of the instance's last run to get past its wipe or bootstrap. A wipe that fails raises,
    so the instance is ended, not kept again; its error is on stderr."""
    box.run(f'sudo rm -f {IDLE_FILE}')
    box.run('{ sudo systemctl stop burst-job; sudo systemctl reset-failed burst-job; } 2>/dev/null; true')
    box.run(box.as_job(f'cd {box.job} && rm -f .burst/exit .burst/exit.tmp && '
                       '{ [ ! -f .burst/log ] || mv .burst/log .burst/log.prev; }'))
    if box.run(box.as_job(wipe_script(box.job, keep)), check=False).returncode != 0:
        raise RuntimeError('clearing ~/job on the kept instance failed, with the error above; it is ended '
                           'rather than kept, and a restart launches a new one')


def small_task_check(cfg, entries, est_minutes, setup_minutes, dry):
    """Refuse a job too small to pay for its instance's overhead and its own setup."""
    least = min_worthwhile_minutes(cfg, entries, setup_minutes)
    if est_minutes >= least:
        return
    med = overhead_median(cfg, entries)[0]
    msg = (f'refused: the job\'s estimated {est_minutes:g} min is under {cfg["smallTaskFactor"]} x (the '
           f'{med:.0f} s overhead median + {setup_minutes:g} min of setup) = {least:.1f} min; run it locally')
    if dry:
        say(msg)
        return
    die(msg, 1)


def record_timing(ledger, lid, est_minutes):
    """After a run: its overhead and job time in the ledger, and a warning when the job was shorter
    than the overhead, so estimates can be checked against what happened."""
    with ledger.locked():
        e = ledger.entries().get(lid, {})
        over = overhead_of(e)
        if over is None:
            return
        ledger.append({'event': 'timing', 'id': lid, 'overheadSeconds': round(over),
                       'jobSeconds': e['jobSeconds'], 'estMinutes': est_minutes})
    if e['jobSeconds'] < over:
        say(f'WARNING: the job took {e["jobSeconds"]} s, less than the {over:.0f} s of overhead around it '
            f'(estimated {est_minutes:g} min): re-estimate before the next run of this kind')


def launch_in_some_zone(cfg, aws, ledger, net, itype, zones, hours, allowance, ip, priv, pub, got, about=None, login=''):
    """(the ledger entry, the error if run-instances reported one although the instance exists);
    the instance id goes into got['iid'] while signals are held. Tries each zone, cheapest first, under the ledger lock:
    reconcile, check the cap for that zone's price, record the intent, launch. A definite error
    marks the intent failed and moves to the next zone; any other failure stops."""
    last = ''
    for zone, price, max_price in zones:
        with ledger.locked():
            problems = reconcile(cfg, aws, ledger, now())
            if problems:
                die('; '.join(problems), 1)
            entry = dict(new_entry(cfg, uuid.uuid4().hex[:16], itype, zone, price, max_price, hours, now(), allowance),
                         **(about or {}))
            cost = charge(cfg, entry, parse_time(entry['start']))
            spent = spend(cfg, ledger.entries(), now())
            if spent + cost > cfg['capPer24h']:
                die(f'refused: ${spent:.2f} counts in the last 24 hours, and this run would add ${cost:.2f}, '
                    f'past the ${cfg["capPer24h"]:.2f} cap', 1)
            ensure_ingress(aws, net['sg'], ip)
            lid = entry['id']
            ledger.append(dict(entry, event='intent'))
            # A signal from here to the "launched" record would leave the ledger without the
            # instance; signals wait until both are done.
            signal.pthread_sigmask(signal.SIG_BLOCK, STOP_SIGNALS)
            try:
                iid, err, definite = launch(aws, run_instances_args(
                    cfg, entry, net['subnets'][zone], net['sg']['GroupId'],
                    user_data(cfg, parse_time(entry['deadline']), priv, pub, login)), lid)
                if iid:
                    ledger.append({'event': 'launched', 'id': lid, 'instance': iid})
                    got['iid'] = iid
                elif definite:
                    ledger.append({'event': 'failed', 'id': lid, 'why': err})
            finally:
                signal.pthread_sigmask(signal.SIG_UNBLOCK, STOP_SIGNALS)
        if iid:
            return entry, err
        if not definite:
            die(f'run-instances failed ({err}); no instance found for token {lid}. The intent counts '
                f'against the cap until a later run or reap finds the instance or rules it out.', 1)
        say(f'{zone}: {err}; trying the next zone')
        last = err
    die(f'no zone could launch {itype}: {last}', 1)


def fetch_results(cfg, ledger, box, lid, spec, iid):
    rpath, local = spec.split(':', 1) if ':' in spec else (spec, os.path.join(cfg['stateDir'], 'results', iid))
    gb = results_size_gb(box, rpath)
    with ledger.locked():
        e = ledger.entries()[lid]
        before = e.get('egressGb', 0.0)      # results earlier runs on this instance downloaded
        extra = (max(e['resultsAllowanceGb'], before + gb) - max(e['resultsAllowanceGb'], before)) * cfg['egressPerGb']
        if extra > 0:
            spent = spend(cfg, ledger.entries(), now())
            if spent + extra > cfg['capPer24h']:
                say(f'results are {gb:.2f} GB, past the {e["resultsAllowanceGb"]} GB allowance with {before:.2f} GB '
                    f'downloaded before, and the ${extra:.2f} more would pass the cap: not downloaded')
                return
        ledger.append({'event': 'egress', 'id': lid, 'gb': round(gb, 4)})
    say(f'downloading {gb:.4f} GB')
    download(box, rpath, local)
    say(f'results in {local}')


# ---------------------------------------------------------------- DryRun, network setup and teardown

def stand_in_network(aws):
    """Before frontier-vpc-setup: the default VPC's subnets and default group, for a DryRun only."""
    vpcs = aws('ec2', 'describe-vpcs', '--filters', 'Name=isDefault,Values=true')['Vpcs']
    if not vpcs:
        die('no default VPC to stand in for the dry run in this region; the calls that need an existing '
            'VPC can\'t be DryRun before the burst network exists', 1)
    v = vpcs[0]['VpcId']
    subs = aws('ec2', 'describe-subnets', '--filters', f'Name=vpc-id,Values={v}')['Subnets']
    sg = aws('ec2', 'describe-security-groups', '--filters', f'Name=vpc-id,Values={v}',
             'Name=group-name,Values=default')['SecurityGroups'][0]
    return {'vpc': v, 'subnets': {s['AvailabilityZone']: s['SubnetId'] for s in subs}, 'sg': sg, 'standIn': True}


def report(results):
    ok = True
    for name, r in results:
        print(f'{"ok  " if r.ok else "FAIL"} {name}: {r.err}')
        ok = ok and r.ok
    return ok


def dry_run(cfg, aws, net, entry, cost, mode, approved):
    """Check the cap without writing the ledger, and DryRun each mutating call the run makes."""
    ledger = Ledger(cfg['stateDir'])
    at = now()
    entries = ledger.entries()
    known = {e.get('instance') for e in entries.values()}
    extra, problems = 0.0, []
    for inst in aws.live_instances():
        if inst['instance'] not in known:
            a = untracked_charge(cfg, inst, at)
            if a is None:
                problems.append(f'{inst["instance"]} lacks cost tags')
            else:
                extra += charge(cfg, a, at)
    spent = spend(cfg, entries, at) + extra
    allowed = spent + cost <= cfg['capPer24h'] and not problems
    for p in problems:
        say(p)
    if net.get('standIn'):
        say('no burst network yet: a real run sets it up first (frontier-vpc-setup\'s logic)')
    refusal = setup_refusal(cfg, aws)
    if refusal:
        say(f'a real run\'s network setup would refuse: {refusal}')
        allowed = False
    if not mode:
        say(f'burst mode is off: a real run refuses until the user runs `{PROG} on`')
        allowed = False
    if not approved:
        allowed = False
    if entry.get('estMinutes') is not None and entry['estMinutes'] < min_worthwhile_minutes(
            cfg, ledger.entries(), entry.get('estSetupMinutes') or 0.0):
        allowed = False
    say(f'${spent:.2f} counts in the last 24 hours + ${cost:.2f} = ${spent + cost:.2f} of the '
        f'${cfg["capPer24h"]:.2f} cap: ' + ('would launch' if allowed else 'would refuse'))
    tag = ' (stand-in: no burst network yet, so the default VPC)' if net.get('standIn') else ''
    with tempfile.TemporaryDirectory() as d:
        priv, pub = keypair(d, 'hostkey')
        args = run_instances_args(cfg, entry, net['subnets'][entry['zone']], net['sg']['GroupId'],
                                  user_data(cfg, parse_time(entry['deadline']), priv, pub, keypair(d, 'login')[1]))
    role = cfg['schedulerRole'].rsplit('/', 1)[-1]
    ok = report([(f'authorize-security-group-ingress{tag}',
                  aws.call('ec2', 'authorize-security-group-ingress', '--group-id', net['sg']['GroupId'],
                           '--protocol', 'tcp', '--port', '22', '--cidr', f'{my_ip()}/32', dry=True)),
                 (f'run-instances{tag}', aws.call(*args, dry=True)),
                 (f'iam get-role {role} (create-schedule has no DryRun; this checks the role it runs as exists)',
                  aws.call('iam', 'get-role', '--role-name', role)),
                 (f'scheduler get-schedule-group {cfg["scheduleGroup"]} (the group the schedule goes in)',
                  aws.call('scheduler', 'get-schedule-group', '--name', cfg['scheduleGroup']))])
    sys.exit(0 if ok and allowed else 1)


def tag_spec(tags):
    tl = [{'Key': k, 'Value': v} for k, v in dict(tags, Name=tags['purpose']).items()]
    return lambda kind: json.dumps([{'ResourceType': kind, 'Tags': tl}])


def setup_network(cfg, aws):
    return init_network(cfg, aws, my_ip(), lambda rec: save_record(cfg, rec))


def cmd_init(cfg, o):
    aws = AWS(cfg)
    aws.check_account()
    if o.dry_run:
        refusal = setup_refusal(cfg, aws)
        if refusal:
            die(refusal, 1)
        if aws.network() is None:
            return init_dry_run(cfg, aws, tag_spec(net_tags(cfg, load_record(cfg) or new_record(cfg))))
        return plan_dry_run(cfg, aws)
    print(setup_network(cfg, aws))


class PlanEC2:
    """Stands in for AWS while init_network runs as a dry run on an existing burst network. Reads go to
    EC2; each create or repair is DryRun, or listed as planned when it needs something only an earlier
    planned call would create. Creates return a placeholder id, so later steps can name it."""
    MADE = {'create-internet-gateway': ('InternetGateway', 'InternetGatewayId'),
            'create-route-table': ('RouteTable', 'RouteTableId'),
            'create-subnet': ('Subnet', 'SubnetId'),
            'create-security-group': (None, 'GroupId')}

    def __init__(self, aws):
        self.aws, self.results, self.planned, self.new = aws, [], [], set()

    def network(self, rec=None):
        return self.aws.network(rec)

    def __call__(self, *a):
        op = a[1]
        if op.startswith('describe-'):
            return self.aws(*a)
        ids = ' '.join(a[i + 1] for i, x in enumerate(a[:-1]) if x.startswith('--') and x.endswith('-id'))
        label = f'{op} {ids}'.strip()
        waits = [x for x in a if x in self.new]
        if waits:
            self.planned.append(f'{label} (needs {waits[0]}, so no DryRun before it exists)')
        elif op == 'modify-subnet-attribute':
            self.planned.append(f'{label} --map-public-ip-on-launch (no DryRun option)')
        else:
            self.results.append((label, self.aws.call(*a, dry=True)))
        if op not in self.MADE:
            return {}
        key, field = self.MADE[op]
        new = f'(new {op[len("create-"):]}' + (f' in {a[a.index("--availability-zone") + 1]})' if op == 'create-subnet' else ')')
        self.new.add(new)
        obj = {field: new, 'Routes': []} if op == 'create-route-table' else {field: new}
        return {key: obj} if key else obj


def plan_dry_run(cfg, aws):
    """The burst network exists: report what is in place, DryRun each call a real setup would make,
    and list the calls that can't be DryRun yet. The record is left as it is."""
    plan = PlanEC2(aws)
    init_network(cfg, plan, my_ip(), lambda rec: None, note=print)
    ok = report(plan.results)
    for p in plan.planned:
        print(f'would {p}')
    if not plan.results and not plan.planned:
        print('nothing to change: the burst network is complete')
    sys.exit(0 if ok else 1)


def setup_refusal(cfg, aws):
    """Why setup can't go ahead, else None: a record for another account or region; a burst-tagged
    VPC or internet gateway in the region, the default VPC aside, that the record doesn't name; or a
    recorded VPC, internet gateway or route table that EC2 still has without the record's tags. For
    the last, setup would otherwise make a second one and overwrite the record, leaving the first
    outside it."""
    rec = load_record(cfg)
    if rec and other_place(cfg, rec):
        return f'refused: {other_place(cfg, rec)}; tear that network down there first, and tell the user'
    mine = rec or {}
    vpcs, igws = burst_tagged(cfg, aws)
    strays = ([v['VpcId'] for v in vpcs if v['VpcId'] != mine.get('vpc')]
              + [g['InternetGatewayId'] for g in igws if g['InternetGatewayId'] != mine.get('igw')])
    if strays:
        return ('refused: ' + ', '.join(strays) + f' carry the burst tags, but the identity record '
                f'({record_path(cfg)}) doesn\'t name them, so teardown, and with it `off`, would refuse; tell '
                'the user')
    want = net_tags(cfg, rec) if rec else {}
    for key, op, out, flt in (('vpc', 'describe-vpcs', 'Vpcs', 'vpc-id'),
                              ('igw', 'describe-internet-gateways', 'InternetGateways', 'internet-gateway-id'),
                              ('routeTable', 'describe-route-tables', 'RouteTables', 'route-table-id')):
        if mine.get(key):
            found = aws('ec2', op, '--filters', f'Name={flt},Values={mine[key]}')[out]
            if found and not has_tags(found[0], want):
                return (f'refused: {mine[key]} is in the identity record but has lost the burst tags or the '
                        'record\'s nonce. Setup would make a second one and leave the first outside the record; '
                        'tell the user')
    return None


def init_network(cfg, aws, ip, save, note=lambda line: None):
    """Bring the burst network to its intended state, step by step, keeping its identity record.
    Each step reuses the resource the record names when EC2 still has it, and otherwise creates it
    and passes the record to `save` at once, so a rerun after a partial setup completes it and
    teardown knows every id. `note` gets a line for each part already in place."""
    refusal = setup_refusal(cfg, aws)
    if refusal:
        raise RuntimeError(refusal)
    rec = load_record(cfg) or new_record(cfg)
    spec = tag_spec(net_tags(cfg, rec))
    flt = tag_filters(net_tags(cfg, rec))
    vpc = recorded_vpc(aws, cfg, rec)
    if vpc:
        note(f'exists: vpc {vpc}')
    else:   # nothing inside a VPC outlives it; only the internet gateway can
        vpc = aws('ec2', 'create-vpc', '--cidr-block', cfg['vpcCidr'], '--tag-specifications', spec('vpc'))['Vpc']['VpcId']
        rec.update(vpc=vpc, cidr=cfg['vpcCidr'], routeTable=None, subnets={}, sg=None)
        save(rec)
    ours = [g for g in aws('ec2', 'describe-internet-gateways', '--filters', *flt)['InternetGateways']
            if g['InternetGatewayId'] == rec.get('igw')]
    if ours:
        igw = ours[0]['InternetGatewayId']
        attached = any(x.get('VpcId') == vpc for x in ours[0].get('Attachments', []))
    else:
        igw = aws('ec2', 'create-internet-gateway', '--tag-specifications', spec('internet-gateway'))['InternetGateway']['InternetGatewayId']
        rec['igw'] = igw
        save(rec)
        attached = False
    if attached:
        note(f'exists: internet gateway {igw}, attached')
    else:
        aws('ec2', 'attach-internet-gateway', '--internet-gateway-id', igw, '--vpc-id', vpc)
    rts = [t for t in aws('ec2', 'describe-route-tables', '--filters', f'Name=vpc-id,Values={vpc}', *flt)['RouteTables']
           if t['RouteTableId'] == rec.get('routeTable')]
    if rts:
        rt = rts[0]
        note(f'exists: route table {rt["RouteTableId"]}')
    else:
        rt = aws('ec2', 'create-route-table', '--vpc-id', vpc, '--tag-specifications', spec('route-table'))['RouteTable']
        rec['routeTable'] = rt['RouteTableId']
        save(rec)
    default = [r for r in rt.get('Routes', []) if r.get('DestinationCidrBlock') == '0.0.0.0/0']
    if not default:
        aws('ec2', 'create-route', '--route-table-id', rt['RouteTableId'], '--destination-cidr-block', '0.0.0.0/0',
            '--gateway-id', igw)
    elif default[0].get('GatewayId') != igw or default[0].get('State') != 'active':
        aws('ec2', 'replace-route', '--route-table-id', rt['RouteTableId'], '--destination-cidr-block', '0.0.0.0/0',
            '--gateway-id', igw)
    else:
        note(f'exists: default route via {igw}')
    subs = {s_['SubnetId']: s_ for s_ in aws('ec2', 'describe-subnets', '--filters', f'Name=vpc-id,Values={vpc}')['Subnets']}
    for az, cidr in cfg['subnets'].items():
        sub_ = subs.get((rec['subnets'].get(az) or {}).get('id'))
        if sub_:
            note(f'exists: subnet {sub_["SubnetId"]} in {az}')
        else:
            sub_ = aws('ec2', 'create-subnet', '--vpc-id', vpc, '--availability-zone', az, '--cidr-block', cidr,
                       '--tag-specifications', spec('subnet'))['Subnet']
            rec['subnets'][az] = {'id': sub_['SubnetId'], 'cidr': cidr}
            save(rec)
        sid = sub_['SubnetId']
        if not sub_.get('MapPublicIpOnLaunch'):
            aws('ec2', 'modify-subnet-attribute', '--subnet-id', sid, '--map-public-ip-on-launch')
        assoc = [a for t in aws('ec2', 'describe-route-tables', '--filters', f'Name=association.subnet-id,Values={sid}')['RouteTables']
                 for a in t.get('Associations', []) if a.get('SubnetId') == sid]
        if not assoc:
            aws('ec2', 'associate-route-table', '--route-table-id', rt['RouteTableId'], '--subnet-id', sid)
        elif assoc[0]['RouteTableId'] != rt['RouteTableId']:
            aws('ec2', 'replace-route-table-association', '--association-id', assoc[0]['RouteTableAssociationId'],
                '--route-table-id', rt['RouteTableId'])
    sgs = [g for g in aws('ec2', 'describe-security-groups', '--filters', f'Name=vpc-id,Values={vpc}',
                          f'Name=group-name,Values={rec["sgName"]}')['SecurityGroups'] if g['GroupId'] == rec.get('sg')]
    if sgs:
        sg = sgs[0]
        note(f'exists: security group {sg["GroupId"]}')
    else:
        gid = aws('ec2', 'create-security-group', '--group-name', rec['sgName'], '--description', f'{PROG}: SSH from one address',
                  '--vpc-id', vpc, '--tag-specifications', spec('security-group'))['GroupId']
        rec['sg'] = gid
        save(rec)
        sg = {'GroupId': gid, 'IpPermissions': []}
    ensure_ingress(aws, sg, ip)
    return (f'burst network ready: {vpc}, subnets {", ".join(sorted(x["id"] for x in rec["subnets"].values()))}, '
            f'route table {rt["RouteTableId"]} via {igw}, security group {sg["GroupId"]}')


def init_dry_run(cfg, aws, spec):
    """DryRun each create or repair call setup makes. The calls that need an object setup would have created
    first take the default VPC's, as stand-ins."""
    sn = stand_in_network(aws)
    v = sn['vpc']
    igws = aws('ec2', 'describe-internet-gateways', '--filters', f'Name=attachment.vpc-id,Values={v}')['InternetGateways']
    rts = aws('ec2', 'describe-route-tables', '--filters', f'Name=vpc-id,Values={v}')['RouteTables']
    assocs = [a['RouteTableAssociationId'] for t in rts for a in t.get('Associations', [])]
    if not (igws and rts and assocs and sn['subnets']):
        die(f'the default VPC {v} lacks an internet gateway, route table association or subnet to stand '
            'in for the dry run', 1)
    igw, rt, assoc = igws[0]['InternetGatewayId'], rts[0]['RouteTableId'], assocs[0]
    sub = sorted(sn['subnets'].values())[0]
    name = cfg['tags']['purpose']
    st = ' (stand-in: the default VPC)'
    ok = report([
        ('create-vpc', aws.call('ec2', 'create-vpc', '--cidr-block', cfg['vpcCidr'], '--tag-specifications', spec('vpc'), dry=True)),
        ('create-internet-gateway', aws.call('ec2', 'create-internet-gateway', '--tag-specifications', spec('internet-gateway'), dry=True)),
        ('attach-internet-gateway' + st, aws.call('ec2', 'attach-internet-gateway', '--internet-gateway-id', igw, '--vpc-id', v, dry=True)),
        ('create-route-table' + st, aws.call('ec2', 'create-route-table', '--vpc-id', v, '--tag-specifications', spec('route-table'), dry=True)),
        ('create-route' + st, aws.call('ec2', 'create-route', '--route-table-id', rt, '--destination-cidr-block', '0.0.0.0/0', '--gateway-id', igw, dry=True)),
        ('replace-route' + st, aws.call('ec2', 'replace-route', '--route-table-id', rt, '--destination-cidr-block', '0.0.0.0/0', '--gateway-id', igw, dry=True)),
        ('create-subnet' + st, aws.call('ec2', 'create-subnet', '--vpc-id', v, '--availability-zone', 'us-west-2a', '--cidr-block', '172.31.250.0/24', '--tag-specifications', spec('subnet'), dry=True)),
        ('associate-route-table' + st, aws.call('ec2', 'associate-route-table', '--route-table-id', rt, '--subnet-id', sub, dry=True)),
        ('replace-route-table-association' + st, aws.call('ec2', 'replace-route-table-association', '--association-id', assoc, '--route-table-id', rt, dry=True)),
        ('create-security-group' + st, aws.call('ec2', 'create-security-group', '--group-name', name, '--description', f'{PROG}: SSH from one address', '--vpc-id', v, '--tag-specifications', spec('security-group'), dry=True)),
        ('authorize-security-group-ingress' + st, aws.call('ec2', 'authorize-security-group-ingress', '--group-id', sn['sg']['GroupId'], '--protocol', 'tcp', '--port', '22', '--cidr', f'{my_ip()}/32', dry=True)),
    ])
    print('not dry-runnable: modify-subnet-attribute (no DryRun option); it sets map-public-ip-on-launch')
    sys.exit(0 if ok else 1)


def not_terminated(aws):
    """Tagged burst instances in any state but terminated."""
    states = LIVE_STATES + [x for x in GONE_STATES if x != 'terminated']
    r = aws('ec2', 'describe-instances', '--filters', *aws.tag_filters(),
            'Name=instance-state-name,Values=' + ','.join(states))
    return [(i['InstanceId'], i['State']['Name']) for res in r.get('Reservations', []) for i in res['Instances']]


def differs(label, res, tags, **fields):
    """Where a resource differs from its record: a field with another value, or a missing tag."""
    out = [f'{label} has {k} {res.get(k)!r}, the record says {v!r}' for k, v in fields.items() if res.get(k) != v]
    if not has_tags(res, tags):
        out.append(f'{label} lacks the burst tags with the record\'s nonce')
    return out


INERT_PEERING = ('deleted', 'rejected', 'expired', 'failed')


def vpc_extras(aws, vid):
    """What the VPC holds that setup never creates and EC2 doesn't make with every VPC."""
    flt = f'Name=vpc-id,Values={vid}'
    out = [f'network interface {n["NetworkInterfaceId"]} in {vid}' for n in
           aws('ec2', 'describe-network-interfaces', '--filters', flt)['NetworkInterfaces']]
    out += [f'network ACL {n["NetworkAclId"]} in {vid}' for n in
            aws('ec2', 'describe-network-acls', '--filters', flt)['NetworkAcls'] if not n.get('IsDefault')]
    out += [f'VPC endpoint {e["VpcEndpointId"]} in {vid}' for e in
            aws('ec2', 'describe-vpc-endpoints', '--filters', flt)['VpcEndpoints']]
    out += [f'NAT gateway {g["NatGatewayId"]} in {vid}' for g in
            aws('ec2', 'describe-nat-gateways', '--filter', flt)['NatGateways'] if g.get('State') != 'deleted']
    out += [f'egress-only internet gateway {g["EgressOnlyInternetGatewayId"]} attached to {vid}' for g in
            aws('ec2', 'describe-egress-only-internet-gateways')['EgressOnlyInternetGateways']
            if any(x.get('VpcId') == vid for x in g.get('Attachments', []))]
    out += [f'virtual private gateway {g["VpnGatewayId"]} attached to {vid}' for g in
            aws('ec2', 'describe-vpn-gateways', '--filters', f'Name=attachment.vpc-id,Values={vid}')['VpnGateways']
            if any(x.get('VpcId') == vid and x.get('State') != 'detached' for x in g.get('VpcAttachments', []))]
    for side in ('requester', 'accepter'):
        out += [f'VPC peering connection {p["VpcPeeringConnectionId"]} with {vid}' for p in
                aws('ec2', 'describe-vpc-peering-connections', '--filters', f'Name={side}-vpc-info.vpc-id,Values={vid}')['VpcPeeringConnections']
                if p.get('Status', {}).get('Code') not in INERT_PEERING]
    return out


def teardown_plan(cfg, aws):
    """([(what, id, the delete call)] in dependency order, [what blocks it]). Only what the identity
    record names is listed, and each blocker makes teardown refuse before its first step: the checks
    the module docstring lists. Burst tags are looked for only on VPCs and internet gateways in this
    region, and the VPC's contents only among the kinds vpc_extras and this function describe. Any
    other dependant meets only the delete call it blocks, as the module docstring says."""
    rec = load_record(cfg)
    if rec and other_place(cfg, rec):
        return [], [other_place(cfg, rec)]
    steps, blockers = [], []
    vpcs, igws = burst_tagged(cfg, aws)
    mine = rec or {}
    blockers += [f'VPC {v["VpcId"]} is not in the identity record' for v in vpcs if v['VpcId'] != mine.get('vpc')]
    blockers += [f'internet gateway {g["InternetGatewayId"]} is not in the identity record'
                 for g in igws if g['InternetGatewayId'] != mine.get('igw')]
    if rec is None:
        return steps, blockers
    want = net_tags(cfg, rec)
    vpc = rec.get('vpc') and next(iter(aws('ec2', 'describe-vpcs', '--filters', f'Name=vpc-id,Values={rec["vpc"]}')['Vpcs']), None)
    igw = rec.get('igw') and next(iter(aws('ec2', 'describe-internet-gateways', '--filters',
                                           f'Name=internet-gateway-id,Values={rec["igw"]}')['InternetGateways']), None)
    if igw:
        blockers += differs(f'internet gateway {igw["InternetGatewayId"]}', igw, want)
    if vpc:
        vid = vpc['VpcId']
        flt = f'Name=vpc-id,Values={vid}'
        blockers += differs(f'VPC {vid}', vpc, want, CidrBlock=rec['cidr'], OwnerId=rec['account'])
        sg = None
        for g in aws('ec2', 'describe-security-groups', '--filters', flt)['SecurityGroups']:
            if g.get('GroupName') == 'default':
                continue
            if g['GroupId'] != rec.get('sg'):
                blockers.append(f'security group {g["GroupId"]} in {vid} is not in the identity record')
                continue
            blockers += differs(f'security group {g["GroupId"]}', g, want, GroupName=rec['sgName'])
            sg = g
        recorded = {x['id']: (az, x['cidr']) for az, x in rec['subnets'].items()}
        subnets = []
        for x in aws('ec2', 'describe-subnets', '--filters', flt)['Subnets']:
            if x['SubnetId'] not in recorded:
                blockers.append(f'subnet {x["SubnetId"]} in {vid} is not in the identity record')
                continue
            az, cidr = recorded[x['SubnetId']]
            blockers += differs(f'subnet {x["SubnetId"]}', x, want, AvailabilityZone=az, CidrBlock=cidr)
            subnets.append(x['SubnetId'])
        rt = None
        for t in aws('ec2', 'describe-route-tables', '--filters', flt)['RouteTables']:
            if any(a.get('Main') for a in t.get('Associations', [])):
                continue
            if t['RouteTableId'] != rec.get('routeTable'):
                blockers.append(f'route table {t["RouteTableId"]} in {vid} is not in the identity record')
                continue
            blockers += differs(f'route table {t["RouteTableId"]}', t, want)
            rt = t
        for g in aws('ec2', 'describe-internet-gateways', '--filters', f'Name=attachment.vpc-id,Values={vid}')['InternetGateways']:
            if g['InternetGatewayId'] != rec.get('igw'):
                blockers.append(f'internet gateway {g["InternetGatewayId"]} is not in the identity record')
        blockers += vpc_extras(aws, vid)
        if sg:
            steps.append(('security group', sg['GroupId'], ['ec2', 'delete-security-group', '--group-id', sg['GroupId']]))
        if rt:
            for a in rt.get('Associations', []):
                if a.get('SubnetId') in subnets:
                    steps.append(('route table association', a['RouteTableAssociationId'],
                                  ['ec2', 'disassociate-route-table', '--association-id', a['RouteTableAssociationId']]))
        for sid in subnets:
            steps.append(('subnet', sid, ['ec2', 'delete-subnet', '--subnet-id', sid]))
        if rt:
            steps.append(('route table', rt['RouteTableId'], ['ec2', 'delete-route-table', '--route-table-id', rt['RouteTableId']]))
    if igw:
        gid = igw['InternetGatewayId']
        for x in igw.get('Attachments', []):
            if vpc and x.get('VpcId') == vpc['VpcId']:
                steps.append(('internet gateway attachment', gid,
                              ['ec2', 'detach-internet-gateway', '--internet-gateway-id', gid, '--vpc-id', x['VpcId']]))
            else:
                blockers.append(f'internet gateway {gid} is attached to {x.get("VpcId")}, not the recorded VPC')
        steps.append(('internet gateway', gid, ['ec2', 'delete-internet-gateway', '--internet-gateway-id', gid]))
    if vpc:
        steps.append(('vpc', vpc['VpcId'], ['ec2', 'delete-vpc', '--vpc-id', vpc['VpcId']]))
    return steps, list(dict.fromkeys(blockers))


def cmd_teardown(cfg, o):
    aws = AWS(cfg)
    aws.check_account()
    sys.exit(teardown(cfg, aws, o.dry_run))


def teardown(cfg, aws, dry, ending=()):
    """0 when the network is gone (or a dry run passed), 1 when refused or a DryRun failed. The
    identity record is deleted once nothing it names is left.
    ending: for `off --dry-run`, the instances its real run terminates first."""
    live = [x for x in not_terminated(aws) if x[0] not in ending]
    steps, blockers = teardown_plan(cfg, aws)
    reaper = 'reaper: loaded' if reaper_loaded(cfg) else 'reaper: not loaded'
    refused = bool(live or blockers)
    if live:
        say('refused: burst instances are not terminated: ' + ', '.join(f'{i} ({st})' for i, st in live)
            + f'. `{PROG} status` lists them; tell the user.')
    if blockers:
        say('refused: teardown deletes only what the identity record names, each matching it exactly, and '
            'these do not fit: ' + '; '.join(blockers) + '. Tell the user, who deals with them by hand.')
    if not steps:
        if not (dry or refused):
            with contextlib.suppress(FileNotFoundError):
                os.remove(record_path(cfg))
        print(f'nothing to tear down; {reaper}')
        return 1 if refused else 0
    if dry or refused:
        for what, rid, _ in steps:
            print(f'would delete {what} {rid}')
    if dry:
        ok = report([(f'{call[1]} {rid}', aws.call(*call, dry=True)) for _, rid, call in steps])
        print(reaper)
        return 0 if ok and not refused else 1
    if refused:
        return 1
    for what, rid, call in steps:
        r = aws.call(*call)
        if not r.ok:
            hint = (' Something inside the VPC that teardown didn\'t list blocks it.'
                    if call[1] == 'delete-vpc' else '')
            die(f'{call[1]} {rid} failed: {r.err}. Stopped; the steps before it are done, and a rerun '
                f'continues from what is left.{hint}', 1)
        print(f'deleted {what} {rid}')
    os.remove(record_path(cfg))
    print(f'burst network torn down; {reaper}')
    return 0


# ---------------------------------------------------------------- burst mode

def mode_path(cfg):
    return os.path.join(cfg['stateDir'], 'burst-mode.json')


def burst_mode(cfg):
    """The activation record while burst mode is on, else None."""
    try:
        with open(mode_path(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def pending_path(cfg):
    return os.path.join(cfg['stateDir'], 'off-pending.json')


def off_pending(cfg):
    """The record of an `off` that has not finished, else None."""
    try:
        with open(pending_path(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def mode_expiry(cfg, mode, entries):
    """When burst mode expires: idleExpiryHours after the later of its activation and the last run's
    start or end. None while a run is open or an instance is kept for a restart, since either keeps
    its ledger entry open."""
    last = parse_time(mode['at'])
    for e in entries.values():
        if not e.get('end') and not e.get('failed'):
            return None
        last = max([last, parse_time(e['start'])] + ([parse_time(e['end'])] if e.get('end') else []))
    return last + dt.timedelta(hours=cfg['idleExpiryHours'])


def expired(cfg, mode, entries, at):
    exp = mode_expiry(cfg, mode, entries)
    return exp is not None and at >= exp


def expiry_line(cfg, mode, entries, at):
    exp = mode_expiry(cfg, mode, entries)
    if exp is None:
        return (f'a run is open or an instance is kept for a restart; it expires {cfg["idleExpiryHours"]:g} h '
                'after the last one ends')
    if at >= exp:
        return f'EXPIRED at {exp:%Y-%m-%d %H:%M}Z; the reaper\'s next pass turns it off'
    return f'expires {exp:%Y-%m-%d %H:%M}Z, {cfg["idleExpiryHours"]:g} h after the last activation or run'


def cmd_on(cfg, o):
    """The reaper first, so burst mode is never on without it. Under the state lock, so an `off`
    in progress finishes first."""
    with StateLock(cfg):
        on_locked(cfg, o)


def on_locked(cfg, o):
    print(install_reaper(cfg))
    with contextlib.suppress(FileNotFoundError):
        os.remove(pending_path(cfg))      # turning burst mode on supersedes an unfinished off
    rec = {'by': o.by or os.environ.get('USER', 'unknown'), 'session': os.environ.get('CLAUDE_CODE_SESSION_ID', ''),
           'at': ts(now())}
    with open(mode_path(cfg) + '.tmp', 'w') as f:
        json.dump(rec, f)
    os.replace(mode_path(cfg) + '.tmp', mode_path(cfg))
    print(f'burst mode on ({rec["by"]}, {rec["at"]}): launches within the ${cfg["capPer24h"]:.2f} cap need no '
          f'further approval. The instance\'s installs still need the user\'s approval, recorded with '
          f'`{PROG} approve-installs`. Burst mode expires after {cfg["idleExpiryHours"]:g} h with no run, when the '
          f'reaper, signed in, runs `{PROG} off`; without a live sign-in it waits for the next one. `off` ends the '
          f'instances the ledger recorded launching and tears the network down. While a tagged instance the ledger '
          f'did not record launching lives, the network stays up')


def cmd_approve_installs(cfg, o):
    """Records the user's approval of the instance's exact install commands, for every run until
    they change."""
    with StateLock(cfg):
        a = {'by': o.by or os.environ.get('USER', 'unknown'), 'at': ts(now()), 'installs': instance_installs(cfg)}
        write_approval(cfg, a)
    print(f'installs approved until the commands change ({a["by"]}, {a["at"]}): {installs_text(cfg)}')


def wait_terminated(aws, iids, timeout=600, every=10):
    end = time.time() + timeout
    left = list(iids)
    while left and time.time() < end:
        left = [i for i in left if aws.state_by_id(i)[0] not in ('terminated', 'notfound')]
        if left:
            time.sleep(every)
    return left


def cmd_off(cfg, o):
    """Under the state lock, so a run launching now finishes its launch first, and `off` then ends it."""
    with StateLock(cfg):
        off_locked(cfg, o)


def off_locked(cfg, o):
    """Burst mode off first, so no run starts; then the instances the ledger recorded launching
    terminated and waited for; then the network torn down; then the reaper uninstalled, last,
    because when the reaper itself runs `off`, uninstalling it ends this process. Until teardown
    completes, off-pending.json stays, the reaper stays, and each `reap` pass reruns this. The
    reaper is loaded here if it isn't already, since `off` can run after burst mode is off, when
    nothing would rerun it."""
    if not o.dry_run:
        os.makedirs(cfg['stateDir'], mode=0o700, exist_ok=True)
        if not off_pending(cfg):
            with open(pending_path(cfg) + '.tmp', 'w') as f:
                json.dump({'at': ts(now())}, f)
            os.replace(pending_path(cfg) + '.tmp', pending_path(cfg))
        with contextlib.suppress(FileNotFoundError):
            os.remove(mode_path(cfg))
        print('burst mode off: no new run starts')
        if not reaper_loaded(cfg):
            print(install_reaper(cfg))
    aws = AWS(cfg)
    aws.check_account()
    if not o.dry_run:      # an unresolved launch whose instance exists becomes one the ledger recorded launching
        with Ledger(cfg['stateDir']).locked() as led:
            reconcile(cfg, aws, led, now())
    entries = Ledger(cfg['stateDir']).entries()
    ours = recorded_instances(entries)
    if o.dry_run:          # what the real off's reconcile would record, looked up without writing the ledger
        ours |= lost_launches(aws, entries)
    tagged = [i for i, _ in not_terminated(aws)]
    live = [i for i in tagged if i in ours]
    if len(live) < len(tagged):
        print('left running, since the ledger did not record launching them: '
              + ', '.join(i for i in tagged if i not in ours) + '. While one lives, teardown refuses and each '
              '`reap` pass retries `off`; tell the user, with the ids')
    if o.dry_run:
        print('would terminate: ' + (', '.join(live) or 'nothing'))
        rc = teardown(cfg, aws, True, ending=set(live))
        print('would uninstall the reaper')
        sys.exit(rc)
    if live:
        ledger = Ledger(cfg['stateDir'])
        if not terminate_and_close(cfg, aws, ledger, live):
            die(f'could not terminate {" ".join(live)}; the network stays up, and the reaper retries `off` '
                f'every 15 minutes. Tell the user, with the ids.', 1)
        left = wait_terminated(aws, live)
        if left:
            die(f'{" ".join(left)} not terminated after 10 minutes; the network stays up, and the reaper retries '
                f'`off` every 15 minutes. Tell the user.', 1)
        with ledger.locked():
            reconcile(cfg, aws, ledger, now())
    rc = teardown(cfg, aws, False)
    if rc != 0:
        die('teardown did not complete; the reaper retries `off` every 15 minutes', 1)
    with contextlib.suppress(FileNotFoundError):
        os.remove(pending_path(cfg))
    print(uninstall_reaper(cfg))
    sys.exit(0)


# ---------------------------------------------------------------- status, reap, prices, ledger

def cmd_status(cfg, o):
    """Read-only: nothing is written. Without a live AWS sign-in it says so, prints what this Mac
    holds, and exits 1."""
    aws = AWS(cfg)
    try:
        aws.check_account()
        signed_in = True
    except RuntimeError as e:
        signed_in = False
        sign_in = re.search(r'token|sso session', str(e), re.I)    # expired, or never signed in on this Mac
        print(f'AWS: PROBLEM, {str(e).rstrip(".")}. Instances and the network can\'t be read, and reaper passes '
              f'fail the same way while the error lasts; tell the user' + (f', who signs in with `aws sso login --profile '
                                                                   f'{cfg["profile"]}`' if sign_in else ''))
    at = now()
    entries = Ledger(cfg['stateDir']).entries()
    known = {e.get('instance') for e in entries.values()}
    extra, unknown = 0.0, 0
    ours = recorded_instances(entries) | (lost_launches(aws, entries) if signed_in else set())
    open_ = {e['instance']: e for e in entries.values() if e.get('instance') and not e.get('end')}
    for i in aws.live_instances() if signed_in else []:
        untagged = i['deadline'] is None or i['maxPrice'] is None
        dl = 'WITHOUT COST TAGS' if untagged else f'deadline {i["deadline"]:%Y-%m-%d %H:%M}Z'
        mark = '' if i['instance'] in ours else '  (the ledger did not record launching it: burst leaves it running)'
        idle = open_.get(i['instance']) and idle_end(cfg, open_[i['instance']])
        if idle:
            mark += (f'  ({idle_label(cfg, open_[i["instance"]])}; it ends by '
                     f'{min(idle, i["deadline"] or idle):%H:%M}Z)')
        print(f'{i["instance"]}  {i["type"]}  {i["state"]}  {i["ip"] or "-"}  {dl}{mark}')
        if i['instance'] not in known:
            a = untracked_charge(cfg, i, at)
            if a:
                extra += charge(cfg, a, at)
            else:
                unknown += 1
    tail = f', plus the unknown cost of {unknown} instance{"s" if unknown != 1 else ""} WITHOUT COST TAGS' if unknown else ''
    if not signed_in:
        tail += ', from the ledger alone'
    print(f'${spend(cfg, entries, at) + extra:.2f} counts in the last 24 hours, of the ${cfg["capPer24h"]:.2f} cap{tail}')
    m = burst_mode(cfg)
    pend = off_pending(cfg)
    if m:
        print(f'burst mode: on ({m.get("by")}, {m.get("at")}); {expiry_line(cfg, m, entries, at)}')
    elif pend:
        mins = (at - parse_time(pend['at'])).total_seconds() / 60
        print(f'burst mode: off, but the `off` started {pend["at"]} ({mins:.0f} min ago) is unfinished; '
              'each reaper pass reruns it')
    else:
        print('burst mode: off')
    print(overhead_line(cfg, entries))
    a = approval_for(cfg)
    state = (f'approved ({a["by"]}, {a["at"]})' if a else 'changed since the user approved them, so `run` refuses'
             if install_approval(cfg) else 'not approved, so `run` refuses')
    print(f'installs: {state}. Every instance runs {installs_text(cfg)}')
    if reaper_loaded(cfg):
        print('reaper: loaded')
    elif m:
        print(f'reaper: NOT loaded, so only each instance\'s own deadline ends it and nothing ends burst mode '
              f'at its expiry; the user\'s `{PROG} on` reinstalls it')
    elif pend:
        print(f'reaper: NOT loaded, so nothing reruns the unfinished `off`')
    else:
        print('reaper: not loaded')
    print(pass_line(cfg, at, bool(m or pend)))
    if not signed_in:
        sys.exit(1)
    steps, blockers = teardown_plan(cfg, aws)
    vpcs = {rid for kind, rid, _ in steps if kind == 'vpc'}
    loose = [rid for kind, rid, _ in steps if kind == 'internet gateway' and not any(
        k == 'internet gateway attachment' and r == rid for k, r, _ in steps)]
    what = ', '.join(sorted(vpcs) + [f'detached internet gateway {g}' for g in loose])
    if not steps and not blockers:
        print('burst network: none')
    elif (m or pend) and not blockers:
        print(f'burst network: {what}')
    else:
        where = f'left while burst mode is off: {what}' if steps and not (m or pend) else what or 'none recorded'
        print(f'burst network: PROBLEM, {where}; report it: '
              + (f'`{PROG} off` can\'t delete it until these are dealt with by hand: ' + '; '.join(blockers)
                 if blockers else f'the user\'s `{PROG} off` deletes it'))


def reaper_paths(cfg):
    label = cfg['reaperLabel']
    return (label, os.path.join(HERE, f'{label}.plist'),
            os.path.expanduser(f'~/Library/LaunchAgents/{label}.plist'),
            os.path.expanduser('~/Library/Logs/frontier-burst'))


def reaper_loaded(cfg):
    label = cfg['reaperLabel']
    return subprocess.run(['launchctl', 'print', f'gui/{os.getuid()}/{label}'], capture_output=True).returncode == 0


def install_reaper(cfg):
    label, src, dst, logs = reaper_paths(cfg)
    dom = f'gui/{os.getuid()}'
    os.makedirs(logs, exist_ok=True)   # launchd won't start a job whose WorkingDirectory is missing
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    if reaper_loaded(cfg):
        subprocess.run(['launchctl', 'bootout', f'{dom}/{label}'], capture_output=True)
    p = subprocess.run(['launchctl', 'bootstrap', dom, dst], capture_output=True, text=True)
    if p.returncode != 0:
        die(f'launchctl bootstrap failed: {p.stderr.strip()}', 1)
    return f'reaper loaded: {dst}, every 15 minutes while this Mac is awake; log in {logs}/reaper.log'


def uninstall_reaper(cfg):
    """The plist is removed before the bootout, because a bootout from inside the reaper's own run
    ends that run."""
    label, _, dst, _ = reaper_paths(cfg)
    with contextlib.suppress(FileNotFoundError):
        os.remove(dst)
    if reaper_loaded(cfg):
        print('reaper unloading', flush=True)
        sys.stderr.flush()
        subprocess.run(['launchctl', 'bootout', f'gui/{os.getuid()}/{label}'], capture_output=True)
    return 'reaper unloaded and removed'


PASS_GAP = dt.timedelta(minutes=30)   # two missed 15-minute passes


def pass_path(cfg):
    return os.path.join(cfg['stateDir'], 'reaper-pass.json')


def last_pass(cfg):
    try:
        with open(pass_path(cfg)) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def pass_line(cfg, at, needed):
    """The reaper's last pass. While burst mode is on or an `off` is unfinished (needed), a failed pass
    or none in PASS_GAP reads as a PROBLEM."""
    p = last_pass(cfg)
    if p is None:
        return 'reaper last pass: PROBLEM, none recorded' if needed else 'reaper last pass: none recorded'
    late = at - parse_time(p['at']) > PASS_GAP
    bad = needed and (p['outcome'] != 'ok' or late)
    return (f'reaper last pass: {"PROBLEM, " if bad else ""}{p["at"]}, {p["outcome"]}'
            + (f'; none since in {PASS_GAP.total_seconds() / 60:.0f} minutes' if needed and late else ''))


def cmd_reap(cfg, o):
    """A pass the reaper runs (FRONTIER_BURST_REAPER=1, set in its plist) records its outcome."""
    if o.dry_run or os.environ.get('FRONTIER_BURST_REAPER') != '1':
        return reap(cfg, o)
    outcome = 'ok'
    try:
        reap(cfg, o)
    except SystemExit as e:
        if e.code not in (0, None):
            outcome = f'failed: {LAST_ERROR[0] if LAST_ERROR else f"exit {e.code}"}'
        raise
    except Exception as e:
        outcome = f'failed: {type(e).__name__}: {e}'
        raise
    finally:
        os.makedirs(cfg['stateDir'], mode=0o700, exist_ok=True)
        with open(pass_path(cfg) + '.tmp', 'w') as f:
            json.dump({'at': ts(now()), 'outcome': outcome}, f)
        os.replace(pass_path(cfg) + '.tmp', pass_path(cfg))


def reap(cfg, o):
    aws = AWS(cfg)
    aws.check_account()
    ledger = Ledger(cfg['stateDir'])
    at = now()
    mode = burst_mode(cfg)
    if o.dry_run:
        targets = reap_targets(cfg, ledger.entries(), aws.live_instances(), at, o.all)
        ok = True
        if targets:
            ok = report([('terminate-instances ' + ' '.join(targets),
                          aws.call('ec2', 'terminate-instances', '--instance-ids', *targets, dry=True))])
        else:
            print('nothing to reap')
        if not mode and off_pending(cfg):
            print(f'an `off` is unfinished; would run `{PROG} off`')
        elif mode and expired(cfg, mode, ledger.entries(), at):
            print(f'burst mode: {expiry_line(cfg, mode, ledger.entries(), at)}; would run `{PROG} off`')
        sys.exit(0 if ok else 1)
    with ledger.locked():
        reconcile(cfg, aws, ledger, at)
        targets = reap_targets(cfg, ledger.entries(), aws.live_instances(), at, o.all)
    ok = True
    if targets:
        ok = terminate_and_close(cfg, aws, ledger, targets)
    else:
        print('nothing to reap')
    if not mode and off_pending(cfg):
        say(f'an `off` is unfinished: running `{PROG} off` again')
        cmd_off(cfg, argparse.Namespace(dry_run=False))
    elif mode and expired(cfg, mode, ledger.entries(), at):
        say(f'burst mode expired after {cfg["idleExpiryHours"]:g} h with no run: turning it off')
        cmd_off(cfg, argparse.Namespace(dry_run=False))
    sys.exit(0 if ok else 1)


def cmd_prices(cfg, o):
    aws = AWS(cfg)
    types = o.types or cfg['candidateTypes']
    vcpus = {t['InstanceType']: t['VCpuInfo']['DefaultVCpus'] for t in
             aws('ec2', 'describe-instance-types', '--instance-types', *types)['InstanceTypes']}
    zones = set(cfg['subnets'])
    rows = sorted((p / vcpus[t], t, z, p) for (t, z), p in aws.spot_prices(types).items() if z in zones)
    print('$/vCPU-h   type          zone         $/h')
    for per, t, z, p in rows:
        print(f'{per:.5f}   {t:<13} {z:<12} {p:.4f}')
    print(overhead_line(cfg, Ledger(cfg['stateDir']).entries()))


def cmd_ledger(cfg, o):
    at = now()
    entries = Ledger(cfg['stateDir']).entries()
    for e in sorted(entries.values(), key=lambda e: e['start']):
        if not (o.all or counts_now(e, at)):
            continue
        job = f'job {e["jobSeconds"]} s exit {e["exit"]}' if e.get('jobSeconds') is not None else 'no job record'
        state = 'closed ' + e['end'] if e.get('end') else idle_label(cfg, e) if idle_end(cfg, e) else 'open'
        print(f'{e["start"]}  {e.get("instance", "(unresolved launch)")}  {e["type"]}  max {e["maxPrice"]}/h  '
              f'{state}  {job}  ${charge(cfg, e, at):.2f}  '
              f'kind {e.get("kind") or "-"}  cmd {json.dumps(e.get("cmd") or "-")}')
    print(f'${spend(cfg, entries, at):.2f} counts in the last 24 hours, of the ${cfg["capPer24h"]:.2f} cap')


NETWORK_COMMANDS = {
    'frontier-vpc-setup': ('create or repair the burst VPC, its gateway, route table, subnets and '
                           'security group', lambda cfg, o: cmd_init(cfg, o)),
    'frontier-vpc-teardown': ('delete the burst network: only what setup\'s identity record names, each '
                              'matching it exactly, in dependency order. Refuses up front while a burst '
                              'instance is not terminated or a check in burst.py\'s docstring fails; '
                              'other kinds of resource meet only the delete call they block',
                              lambda cfg, o: cmd_teardown(cfg, o)),
}


def main():
    name = os.path.basename(sys.argv[0])
    if name in NETWORK_COMMANDS:
        what, fn = NETWORK_COMMANDS[name]
        ap = argparse.ArgumentParser(prog=name, description=what)
        ap.add_argument('--dry-run', action='store_true',
                        help='DryRun every call that has it, and list what would change; changes nothing')
        o = ap.parse_args()
        try:
            fn(load_config(), o)
        except RuntimeError as e:
            die(str(e), 1)
        return
    ap = argparse.ArgumentParser(prog=PROG, description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='sub', required=True)
    r = sub.add_parser('run', help='run one job on a spot instance, a new one or one kept after a failed or '
                       'interrupted run of the same job (the same --kind, instance type and install commands at launch, '
                       'dnf + bootstrap)')
    r.add_argument('--hours', type=float,
                   help='the hard lifetime from launch, at most maxHours (default: 2M + S + the median overhead, '
                        'rounded up to whole hours). A restart reuses a kept instance only with H left before its '
                        'deadline, or 2M + S minutes when --hours isn\'t given')
    r.add_argument('--est-minutes', type=float, required=True, metavar='M',
                   help='the job\'s expected wall time on the instance, setup excluded: a job under '
                        'smallTaskFactor x (the median overhead + S) is refused')
    r.add_argument('--est-setup-minutes', type=float, default=0.0, metavar='S',
                   help='the expected time of --setup on the instance (default 0)')
    r.add_argument('--kind', required=True,
                   help='a label for this kind of job, such as "strizh bench sweep"; the ledger records it, so the '
                        'next estimate can scale from the latest run of the same kind. A restart with the same label, '
                        'instance type and install commands at launch (dnf + bootstrap) reuses the instance kept '
                        'after a failed or interrupted run of it, since that instance is that type and ran those '
                        'commands. One nobody restarts ends after idleLimitMinutes')
    r.add_argument('--up', action='append', metavar='DIR[:DEST]',
                   help='upload the git-tracked files under DIR (never .git, never untracked files) to ~/job/DEST '
                        '(default: DIR\'s name); repeat for more directories')
    r.add_argument('--up-untracked', action='append', metavar='DIR[:DEST]',
                   help='upload every file under a directory that is not in git, but the excludes in config.json')
    r.add_argument('--cmd', required=True, help='the command, run in ~/job as the job user. Before the run, get your '
                   'user\'s approval of each install in it, by its exact command')
    r.add_argument('--setup', help='run in ~/job before the command, as the job user. Before the run, get your '
                   'user\'s approval of each install in it, by its exact command')
    r.add_argument('--results', metavar='PATH[:LOCAL]',
                   help='a directory under ~/job downloaded after the command (LOCAL defaults to '
                        '<stateDir>/results/<instance id>, outside any repo)')
    r.add_argument('--results-gb', type=float, help='the results allowance charged up front (default: config.json)')
    r.add_argument('--type', help='instance type (default: defaultType in config.json)')
    r.add_argument('--max-price', type=float, help='spot max price, $/h (default: maxPriceFactor x the price now)')
    r.add_argument('--dry-run', action='store_true',
                   help='check the cap without writing the ledger, and DryRun every mutating call; launches nothing')
    on = sub.add_parser('on', help='turn burst mode on and install the reaper: the user\'s approval of launches '
                        'within the cap')
    on.add_argument('--by', help='who approved (default: $USER)')
    ai = sub.add_parser('approve-installs', help='record the user\'s approval of the instance\'s install commands, '
                        'which `status` lists, for every run until they change')
    ai.add_argument('--by', help='who approved (default: $USER)')
    off = sub.add_parser('off', help='turn burst mode off: end the instances the ledger recorded launching, tear the '
                         'network down, then uninstall the reaper')
    off.add_argument('--dry-run', action='store_true')
    sub.add_parser('status', help='live tagged instances and the spend counted in the last 24 hours (read-only)')
    rp = sub.add_parser('reap', help='terminate the instances the ledger recorded launching once past their deadline '
                        'or idle limit (with --all, every one of them), and run off once burst mode has expired or '
                        'while an off is unfinished')
    rp.add_argument('--all', action='store_true')
    rp.add_argument('--dry-run', action='store_true')
    pp = sub.add_parser('prices', help='current spot prices per vCPU for the candidate types')
    pp.add_argument('types', nargs='*')
    lg = sub.add_parser('ledger', help='the runs inside the last 24 hours, with kind, job time and charge')
    lg.add_argument('--all', action='store_true', help='every run, not just the last 24 hours')
    o = ap.parse_args()
    cfg = load_config()
    try:
        {'on': cmd_on, 'off': cmd_off, 'approve-installs': cmd_approve_installs, 'run': cmd_run, 'status': cmd_status, 'reap': cmd_reap, 'prices': cmd_prices,
         'ledger': cmd_ledger}[o.sub](cfg, o)
    except RuntimeError as e:
        die(str(e), 1)


if __name__ == '__main__':
    main()
