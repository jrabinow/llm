---
name: aws-vpn-debug
description: >
  Use when debugging AWS Site-to-Site VPN connectivity failures — tunnel is Up
  but traffic doesn't reach destination. Covers the four independent layers that
  can each silently block traffic and the diagnostic sequence to isolate which one.
  Work in progress: lessons from one incident, not exhaustive.
---

# AWS VPN Connectivity Debugging

> Work in progress. Lessons distilled from one real incident; not exhaustive.

## The core insight

"Tunnel Up" means IPSec phase 1/2 negotiated. It says nothing about whether specific
traffic from a specific source reaches a specific destination. There are four
independent layers, any of which can silently drop traffic without returning an error.

The tell: TCP timeout (not connection refused). Silent drop = security group or missing
route. Connection refused = something is reachable but not listening.

## Layer 1: Security Groups (most common failure)

Security groups are stateful packet filters. A no-match rule **silently drops** —
the client sees a TCP timeout, not a connection refused.

**What to check:** does the target resource's SG allow ingress from the VPN client CIDR?

- VPN clients source from the on-prem network (e.g. `10.9.0.0/16`)
- Internal ALBs are typically configured to allow only VPC CIDRs —
  the VPN network falls outside unless explicitly added
- Check SGs on both the load balancer and the target ECS task

```bash
aws ec2 describe-security-groups --region us-west-2 \
  --filters "Name=group-name,Values=*<name>*" \
  --query 'SecurityGroups[].{Id:GroupId,Name:GroupName,Ingress:IpPermissions}' \
  --output json
```

**Fix:** add the VPN network CIDR to the ingress rules of the relevant security groups.
Where ingress CIDRs are managed via a shared variable (common in Terraform modules),
adding the VPN CIDR there propagates the fix to all resources that use it.

## Layer 2: VPC Route Tables (return path)

IPSec carries traffic from on-prem into the VPC. But the VPC subnet's route table
controls the **return path** for responses. Without a route via the VGW, responses
are dropped silently — the connection times out from the client's side.

**Required route** on any subnet whose resources serve VPN clients:
```
10.9.0.0/16  →  <vgw-id>
```

```bash
aws ec2 describe-route-tables --region us-west-2 \
  --filters "Name=association.subnet-id,Values=<subnet-id>" \
  --query 'RouteTables[].Routes[?DestinationCidrBlock==`10.9.0.0/16`]'
```


## Layer 3: IKE Traffic Selectors

The **Local** and **Remote IPv4 CIDRs** in the VPN connection config are IKE phase-2
traffic selectors — a coarse packet filter applied at the IPSec layer, before routing.
Packets outside these ranges are dropped at the tunnel, regardless of SGs and routes.

Naming is from the **on-prem perspective**:
- **Local CIDR** = on-prem network (e.g. `10.9.0.0/16`)
- **Remote CIDR** = AWS VPC network (e.g. `10.0.0.0/14`)

```bash
aws ec2 describe-vpn-connections --region us-west-2 \
  --query 'VpnConnections[].Options.{Local:LocalIpv4NetworkCidr,Remote:RemoteIpv4NetworkCidr}'
```

**What to check:** does the client's source IP fall within Local CIDR? Does the
destination IP fall within Remote CIDR?

## Layer 4: Static Routes

Static routes are a second, finer-grained check layered on top of traffic selectors.
They enumerate the specific on-prem subnets the VGW will accept and forward. A subnet
can be inside the Local CIDR and still be unreachable with no matching static route.

```bash
aws ec2 describe-vpn-connections --region us-west-2 \
  --query 'VpnConnections[?VpnConnectionId==`<vpn-id>`].Routes'
```

## Diagnostic sequence

1. **Confirm tunnel status** — are both tunnels Up?
   ```bash
   aws ec2 describe-vpn-connections --region us-west-2 \
     --query 'VpnConnections[].VgwTelemetry[].{IP:OutsideIpAddress,Status:Status}'
   ```
2. Identify client source IP (which on-prem subnet?) and target destination
3. **Check SG ingress** on the target resource — does it allow the client CIDR?
4. **Check route table** on the target subnet — return route via VGW present?
5. **Check traffic selectors** — client IP within Local CIDR, destination within Remote?
6. **Check static routes** — client subnet listed?

If all six pass and it still fails: check NACLs (subnet-level stateless filter,
stateful SGs are more common but NACLs are worth checking last).

