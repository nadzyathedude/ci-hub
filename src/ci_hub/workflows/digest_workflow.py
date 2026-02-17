"""Temporal workflow for weekly digest generation."""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ci_hub.workflows.activities import generate_digest


@workflow.defn
class DigestWorkflow:
    """Weekly digest workflow: generate digest → sleep 7 days → repeat."""

    @workflow.run
    async def run(self, competitor_ids: list[str]) -> None:
        # Generate the weekly digest
        await workflow.execute_activity(
            generate_digest,
            args=[competitor_ids],
            start_to_close_timeout=timedelta(minutes=30),
            retry_policy=workflow.RetryPolicy(
                initial_interval=timedelta(seconds=30),
                maximum_interval=timedelta(minutes=10),
                maximum_attempts=3,
            ),
        )

        # Sleep until next week
        await workflow.sleep(timedelta(days=7))

        # Continue as new to keep history bounded
        workflow.continue_as_new(args=[competitor_ids])
