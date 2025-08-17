from __future__ import annotations
import sys, importlib
from rich.console import Console
from playwright.sync_api import sync_playwright
from qman_login.config import Settings
from qman_login.util.io import ARTIFACTS, write_json

console = Console()

def load_driver(broker_name: str):
    """
    Dynamically import qman_login.brokers.<lower> and get a class named `Driver`
    (or a class whose .name matches). Each driver will export `Driver`.
    """
    mod_name = f"qman_login.brokers.{broker_name.lower()}"
    try:
        mod = importlib.import_module(mod_name)
    except ModuleNotFoundError:
        console.print(f"[yellow]Skipping {broker_name} (no driver module found)[/yellow]")
        return None
    Driver = getattr(mod, "Driver", None)
    if not Driver:
        console.print(f"[yellow]Skipping {broker_name} (Driver class not exported)[/yellow]")
        return None
    return Driver()

def main() -> None:
    settings = Settings()
    broker_names = settings.normalized_brokers()

    drivers = []
    for name in broker_names:
        drv = load_driver(name)
        if drv:
            drivers.append(drv)

    if not drivers:
        console.print("[red]No valid brokers configured/drivers missing.[/red]")
        sys.exit(2)

    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=settings.HEADLESS)
        for d in drivers:
            console.print(f"[cyan]→ Logging in: {d.name}[/cyan]")
            res = d.run(browser, settings)
            results.append(res.__dict__)
            status = "[green]OK[/green]" if res.ok else f"[red]FAIL[/red] - {res.error}"
            console.print(f"   {d.name}: {status}")
        browser.close()

    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    from datetime import datetime, timezone
    write_json("results.json", {"at": datetime.now(timezone.utc).isoformat(), "results": results})
    sys.exit(0 if all(r["ok"] for r in results) else 1)

if __name__ == "__main__":
    main()
