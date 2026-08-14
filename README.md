# AWS-Native Blue/Green CI/CD Pipeline

A weekend project for hands-on practice with the AWS DevOps Professional exam
domains that tend to be underrepresented if your background is
Jenkins/Terraform/EKS-heavy (like most self-managed portfolios): native
**CodePipeline, CodeBuild, CodeDeploy blue/green deployments, and
CloudWatch-triggered automatic rollback.**

## What it builds

A simple Flask app runs on ECS Fargate behind an ALB. Every push to `main`:

1. **CodeBuild** builds a Docker image, pushes it to ECR, and generates the
   deploy artifacts CodeDeploy needs.
2. **Manual approval** gate (simulates a prod change-control step).
3. **CodeDeploy** stands up a *green* task set alongside the running *blue*
   one, shifts traffic 10% every minute (`ECSLinear10PercentEvery1Minutes`),
   and watches a CloudWatch alarm on 5xx errors. If the alarm trips, it
   automatically rolls back to blue — no manual intervention.

## Repo layout

```
app/                          Sample Flask app + Dockerfile
infrastructure/
  network.yaml                 VPC, ALB, blue/green target groups, listeners
  ecs-service.yaml             ECS cluster, task def, CODE_DEPLOY-controlled service
  pipeline.yaml                ECR, CodeBuild, CodeDeploy, alarms, CodePipeline
pipeline/
  buildspec.yml                 CodeBuild build steps
  taskdef-template.json         Task def template (buildspec fills in role ARNs)
  appspec.yaml                  CodeDeploy ECS appspec
```

## Setup order

**1. Push this repo to GitHub** (e.g. `gitsohel1030m/aws-bluegreen-pipeline`).

**2. Create a CodeStar Connection to GitHub** (one-time, console only —
CloudFormation can't do the OAuth handshake):
Developer Tools → Settings → Connections → Create connection → GitHub →
authorize → copy the connection ARN.

**3. Deploy the three stacks in order**, matching the `NetworkStackName` /
`ECSStackName` defaults used for cross-stack imports:

```bash
aws cloudformation deploy \
  --template-file infrastructure/network.yaml \
  --stack-name bluegreen-network \
  --capabilities CAPABILITY_NAMED_IAM

aws cloudformation deploy \
  --template-file infrastructure/ecs-service.yaml \
  --stack-name bluegreen-ecs \
  --capabilities CAPABILITY_NAMED_IAM

aws cloudformation deploy \
  --template-file infrastructure/pipeline.yaml \
  --stack-name bluegreen-pipeline \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides \
    GitHubConnectionArn=<your-connection-arn> \
    GitHubRepoId=<your-username>/aws-bluegreen-pipeline
```

**4. Push a commit.** The pipeline triggers automatically via the CodeStar
connection's webhook. Approve the manual approval step in the CodePipeline
console when it pauses.

**5. Check the app:**

```bash
aws cloudformation describe-stacks --stack-name bluegreen-network \
  --query "Stacks[0].Outputs[?OutputKey=='ALBDNSName'].OutputValue" --output text
```

Hit `http://<alb-dns-name>/` — you'll see `"version": "v1"`.

## Testing the parts that actually matter for the exam

**See the traffic shift happen:** bump `APP_VERSION=v2` in the Dockerfile (or
pass it as a build ARG), push, and `watch curl http://<alb-dns>/` during the
deploy. You'll see the response flip from v1 to v2 gradually as CodeDeploy
shifts traffic in 10% increments.

**Trigger a rollback on purpose:** deploy a build where `/health` returns a
5xx, or manually push the target group's 5xx count up. Watch the `High5xxAlarm`
go into `ALARM` and confirm CodeDeploy automatically stops the deployment and
routes 100% of traffic back to blue.

**Test before it's live:** hit `http://<alb-dns>:8080/` (the test listener)
during a deployment — that's the green target group directly, useful for
smoke-testing before traffic actually shifts.

## Known gaps / things to harden if you want to go further

- IAM policies here are functional but broad in a couple of places
  (`Resource: "*"` on some CodeDeploy/ECS actions) — worth scoping down to
  specific ARNs as a follow-up exercise.
- No HTTPS — add an ACM cert + HTTPS listener if you want to practice that too.
- Single AZ pair, no auto-scaling — intentionally left out since the point of
  this project is the deployment pipeline, not HA (that's a separate project
  in your queue).
- Deleting stacks: delete in reverse order (pipeline → ecs-service → network),
  and empty the ECR repo and S3 artifact bucket first or the deletes will fail.
