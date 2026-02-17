"""Temporal workflow for hourly monitoring cycles."""

from __future__ import annotations

from datetime import timedelta

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from ci_hub.workflows.activities import index_results_to_rag, run_monitoring_cycle


@workflow.defn
class MonitorWorkflow:
    """Hourly monitoring workflow: run cycle → index results → sleep → repeat."""

    @workflow.run
    async def run(self, competitor_ids: list[str], interval_hours: int = 1) -> None:
        while True:
            # Run the monitoring cycle
            results = await workflow.execute_activity(
                run_monitoring_cycle,
                args=[competitor_ids],
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=workflow.RetryPolicy(
                    initial_interval=timedelta(seconds=10),
                    maximum_interval=timedelta(minutes=5),
                    maximum_attempts=3,
                ),
            )

            # Index results to RAG
            await workflow.execute_activity(
                index_results_to_rag,
                args=[results],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=workflow.RetryPolicy(
                    maximum_attempts=2,
                ),
            )

            # Sleep until next cycle
            await workflow.sleep(timedelta(hours=interval_hours))

            # Use continue_as_new to prevent history from growing unbounded
            workflow.continue_as_new(args=[competitor_ids, interval_hours])
