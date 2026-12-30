# DevOps Task Board — Solution

## 1. Overview

This project deploys a Python Task Board application on Amazon EKS,
uses Amazon RDS PostgreSQL for persistent task storage, provisions
infrastructure with Terraform, and applies Kubernetes health checks,
resource limits, network policies, and horizontal autoscaling.

## 2. Architecture

See `architecture.mmd` for the Mermaid architecture diagram.

Main components:
- Python application, containerized with Docker.
- Amazon EKS with Kubernetes Deployment and ClusterIP Service.
- Amazon RDS PostgreSQL in private subnets.
- Kubernetes Secret for database credentials and ConfigMap for
  non-sensitive database settings.
- Liveness and readiness probes.
- CPU-based Horizontal Pod Autoscaler (2–5 replicas, 60% target).
- NetworkPolicies for default-deny traffic, DNS, PostgreSQL, and
  approved access from the tools namespace.
- Terraform remote state stored in S3 with locking.

## 3. Repository layout

- `devops-task-board/`: application code and static assets.
- `Dockerfile`, `.dockerignore`: container build configuration.
- `k8s/`: Kubernetes resource manifests.
- `terraform/`: AWS infrastructure configuration.
- `architecture.mmd`: architecture diagram source.
- `test/`: application tests.
- `readme.md`: original project instructions.

## 4. Deployment and verification

Run commands from the project directory on the configured AWS
administration host.

### Terraform checks

```bash
cd terraform
terraform fmt -check
terraform validate
terraform plan
```

Review the plan before applying changes. The configuration uses a
remote S3 backend. Do not commit state files, plan files, credentials,
or secret variable files.

### Kubernetes checks

```bash
kubectl get nodes
kubectl get deployment,service,hpa -n task-board
kubectl get pods -n task-board -o wide
kubectl top nodes
kubectl top pods -n task-board
```

### Application endpoints

From a client allowed by the NetworkPolicies:

```bash
curl -i http://task-board.task-board.svc.cluster.local/healthcheck
curl -i http://task-board.task-board.svc.cluster.local/readyz
curl -i http://task-board.task-board.svc.cluster.local/api/tasks
```

Expected under healthy conditions: HTTP 200 for these endpoints.

### Autoscaling

```bash
kubectl get hpa task-board -n task-board
kubectl describe hpa task-board -n task-board
```

The configured HPA target is 60% CPU utilization, with a minimum of
2 and maximum of 5 replicas. A load test previously demonstrated
scale-out from 2 to 5 and scale-in back to 2.

## 5. Security considerations

- Database credentials are supplied through a Kubernetes Secret.
- ConfigMap is intended for non-sensitive configuration.
- Kubernetes Secret values are base64-encoded by default; base64 is
  not encryption. Restrict RBAC access and protect the cluster.
- Database access should remain private and restricted to the
  application/node security group as designed.
- NetworkPolicies provide an additional layer of traffic control.
- The application container runs as a non-root user.
- Do not store credentials, Terraform state, or plan files in Git.

## 6. Verification evidence status

Confirmed from the recorded terminal output:
- Terraform formatting and validation succeeded.
- Deployment reached 2/2 available replicas.
- `/healthcheck`, `/readyz`, and `/api/tasks` returned HTTP 200.
- HPA scaled from 2 to 5 under load and returned to 2 after load ended.
- `tools` namespace access was allowed and default namespace access
  was blocked in the recorded network-policy test.
- Direct external HTTPS access from an application pod was blocked.
- A PostgreSQL database connection was previously verified.

Before final submission, preserve evidence confirming:
- Task persistence across an application pod restart.
- Consistent database-backed results across replicas.
- Recovery from an invalid database configuration/failed rollout.
- Readiness failure and recovery when database access is blocked
  and restored.
- All required assessment questions and teardown verification.

Do not mark these remaining checks complete without their actual
test output.

## 7. Troubleshooting

```bash
kubectl describe pods -n task-board
kubectl logs deployment/task-board -n task-board
kubectl describe hpa task-board -n task-board
kubectl get networkpolicy -n task-board
kubectl get events -n task-board --sort-by=.lastTimestamp
```

Check pod events, application logs, database connectivity, probes,
resource metrics, and NetworkPolicy rules before changing resources.

## 8. Teardown

Only after saving required evidence and confirming that no further
assessment work requires the infrastructure:

1. Review the Terraform workspace and active AWS resources.
2. Run `terraform plan -destroy` and review the proposed deletions.
3. Run `terraform destroy` only after confirming the plan.
4. Verify the EKS cluster, node group, RDS instance, NAT gateway,
   elastic IPs, and other created resources have been removed.
5. Keep the remote state bucket until teardown has been verified.
   Delete it last only if it was created solely for this project and
   is no longer required.

AWS infrastructure can incur ongoing charges. Verify that no
unneeded resources remain.

## Final assessment notes

### Recorded verification results

The following results were recorded during the assessment workflow. Refer to
the original terminal output for the detailed commands and evidence.

- Terraform formatting and validation were reported successful.
- The Kubernetes Deployment completed its rollout with two available replicas.
- The application health, readiness, and task-list endpoints were previously
  verified to return HTTP 200.
- The HPA metrics were available, and scale-out/scale-in were reported tested.
- NetworkPolicy testing reported access from the tools namespace was allowed
  and access from the default namespace was blocked.
- External HTTPS egress from an application Pod was reported blocked.
- PostgreSQL connectivity and task persistence across a Deployment restart
  were reported verified.
- Responses from separate replicas were reported to contain consistent data.
- An invalid database hostname caused readiness to fail and blocked rollout
  completion; restoring the original configuration recovered the Deployment.
- The final API check reported that temporary task ID 5 was absent.
- The current recorded Deployment status is two of two replicas available.

These are recorded assessment results, not a claim that this audit reran each
test. Preserve the original terminal outputs as submission evidence.

### Python test suite limitation

Running the existing test/test_app.py failed during test collection because
the test expects app/app.py, which does not exist in the current repository
layout. The application is located at devops-task-board/app.py. The project
instructions describe the existing tests as tests for the original in-memory
application and state that they are not part of this assessment. This
collection error alone does not establish a defect in the PostgreSQL-backed
application. No application changes should be made solely to hide this error.

### Assessment questions

**What can go wrong if two people run Terraform apply without state locking?**

Both operations can read the same old state and make conflicting changes.
This can create duplicate resources or inconsistent state. State locking
serializes operations that modify the same state.

**Are Base64-encoded Kubernetes Secrets encrypted? Who can read them?**

No. Base64 is encoding, not encryption. Users and service accounts with
sufficient Kubernetes RBAC permissions can read Secrets. Restrict access and
configure encryption at rest where required.

**What does egress NetworkPolicy add when the RDS security group already
restricts database access?**

The database security group controls which network sources may connect to
RDS. The egress NetworkPolicy controls which outbound connections application
Pods may initiate. Together they provide defense in depth.

### Infrastructure CIDR note

The assessment specifies VPC CIDR 10.0.0.0/16. This implementation was
configured with 10.1.0.0/16 to avoid overlapping with an existing VPC.
Confirm that this deviation is acceptable under the assessment rubric.

### Finalization and cost

Before submission, verify all required files are committed and pushed, and
confirm no real credentials, Terraform state, or plan files are tracked.
After preserving evidence and pushing the submission, destroy assessment
infrastructure when it is no longer needed. Verify that billable resources
are gone. Retain remote Terraform state until teardown has succeeded and
the state is no longer needed.
