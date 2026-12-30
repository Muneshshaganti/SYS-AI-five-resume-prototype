# Infrastructure templates

This directory contains deployment templates for the existing AWS architecture. Templates are explicit opt-in deployment inputs; adding them to source control does not change AWS resources by itself.

See [ATS production acceptance](../docs/ATS_PRODUCTION_ACCEPTANCE.md) before deployment. The ATS monitoring stack only creates CloudWatch alarms against existing Lambda/SQS resources and an existing SNS notification topic.
