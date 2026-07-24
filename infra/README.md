# Infrastructure (AWS CDK, Python)

PRD §8. Six stacks, deployed in this order (each depends on outputs from
the ones before it — `app.py` wires them):

1. **Network** — VPC, no NAT Gateway by default (see its docstring for the
   cost/Cognito trade-off this implies).
2. **Data** — RDS Postgres (`db.t4g.micro`, deletion-protected, 7-day
   backups) + the S3 screenshots bucket.
3. **Auth** — Cognito user pool + app client. The one user is provisioned
   manually (below), not through a sign-up form that doesn't need to exist.
4. **Compute** — the API Lambda (container image, built from `../backend`)
   + a public Function URL. The Cognito JWT check happens in the app layer
   (`app/core/auth.py`), not at this layer.
5. **Frontend** — S3 (static build) + CloudFront, `/api/*` routed to the
   Lambda Function URL.
6. **Monitoring** — CloudWatch alarms (Lambda errors/throttles) + the $10
   billing budget PRD §8 asks for before deploying anything, all emailed
   via SNS.

## What's been verified, and what hasn't

`app.py` has been run locally (`python app.py`, not `cdk deploy`) with a
fake `alert_email`, which synthesizes all six stacks to CloudFormation
templates and — because `ComputeStack` builds the backend's Docker image as
part of synthesizing the Lambda asset — proves the container actually
builds. Spot-checked the output templates for the properties that matter
(RDS deletion protection/backups/instance class, Lambda memory/timeout/env
vars, CloudFront's SPA error-response rewrite and `/api/*` behavior).

**Nothing has been deployed.** `cdk deploy` talks to a real AWS account,
provisions real (billable) resources, and needs credentials that aren't
available here — that's a deliberate line this repo's automation doesn't
cross without you explicitly running it yourself.

## Prerequisites

- AWS CLI configured with credentials for the target account
- Node.js (for the `cdk` CLI: `npm install -g aws-cdk`)
- Docker running (the Lambda is a container image)
- `pip install -r requirements.txt` inside `infra/` (a `.venv` is expected,
  same convention as `backend/`)

## First deploy

```bash
cd infra
cdk bootstrap aws://ACCOUNT_ID/REGION   # once per account/region
cdk deploy --all -c alert_email=you@example.com
```

Add `-c domain_name=journal.example.com -c hosted_zone_id=Z0123...` if you
have a Route 53 hosted zone and want a custom domain instead of the default
`*.cloudfront.net` one. Add `-c auth_enabled=true` once you're ready to
require Cognito login — see `stacks/network_stack.py`'s docstring first,
since that flag also switches the VPC to using a NAT Gateway (~$32/month)
so the Lambda can reach Cognito's public JWKS endpoint.

## After the first deploy

**Run migrations against the real database.** RDS sits in an isolated
subnet with no public endpoint, so run these from something with network
access to the VPC (an SSM-forwarded session, a bastion, or temporarily via
the Lambda console's test invoke with a one-off migration handler — pick
whichever you're set up for):

```bash
DATABASE_URL=postgresql+psycopg://... alembic upgrade head
```

Migrations are deliberately *not* run automatically on every Lambda cold
start — concurrent invocations racing a schema migration is a real failure
mode, and at single-user scale a manual step is simpler and safer than
building that automation.

**Create the one Cognito user** (skip if `auth_enabled` is false):

```bash
aws cognito-idp admin-create-user \
  --user-pool-id <UserPoolId from the Auth stack output> \
  --username you@example.com \
  --user-attributes Name=email,Value=you@example.com Name=email_verified,Value=true \
  --message-action SUPPRESS

aws cognito-idp admin-set-user-password \
  --user-pool-id <UserPoolId> \
  --username you@example.com \
  --password 'a-real-password' \
  --permanent
```

**Deploy the frontend build.** CDK provisions the S3 bucket and CloudFront
distribution but doesn't bundle the built frontend as a CDK asset (that
would make `cdk synth` depend on a frontend build having already
happened — see `stacks/frontend_stack.py`'s docstring):

```bash
cd ../frontend
npm run build
aws s3 sync dist/ s3://<StaticBucketName from the Frontend stack output> --delete
aws cloudfront create-invalidation --distribution-id <DistId> --paths '/*'
```

## Estimated cost

Near zero in year one under the RDS free tier; roughly $15-20/month after,
per PRD §8 — assuming `auth_enabled` stays false (no NAT Gateway). Flipping
it on adds ~$32/month for the NAT Gateway.
