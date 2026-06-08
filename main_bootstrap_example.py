"""Example host process integration for auto-starting `mcp_service`."""

from time import sleep

from mcp_service import launch_mcp_service


def run_main():
    # Replace with your main program logic.
    print("main program start")
    sleep(1)
    print("main program end")


if __name__ == "__main__":
    # The MCP services will start before main logic and stop automatically on exit.
    with launch_mcp_service(
        env_file=".env",
        backends=["postgres", "clickhouse", "mysql"],
        postgres_args=["--access-mode", "restricted"],
        skip_if_missing=False,
    ) as svc:
        print(f"MCP service running: {svc.is_running()}")
        print(f"Available backends: {svc.started_backends()}")
        run_main()
