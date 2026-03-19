"""CLI tool for agent-memory."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from agent_memory.core import AgentMemory

app = typer.Typer(
    name="agent-memory",
    help="Layered memory system for AI agents.",
    no_args_is_help=True,
)
console = Console()

_memory: AgentMemory | None = None


def _get_memory(path: str = "./memory_store") -> AgentMemory:
    global _memory
    if _memory is None:
        _memory = AgentMemory(storage_path=path)
    return _memory


@app.command()
def store(
    text: str = typer.Argument(..., help="Memory text to store"),
    category: str = typer.Option("other", "--category", "-c", help="Memory category"),
    importance: float = typer.Option(0.7, "--importance", "-i", help="Importance score 0-1"),
    source: str = typer.Option(None, "--source", "-s", help="Source file or origin"),
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Store a new memory."""
    mem = _get_memory(path)
    item = mem.store(text=text, category=category, importance=importance, source=source)
    if item:
        console.print(f"[green]✓[/green] Stored: [{item.id}] {item.text[:60]}")
    else:
        console.print("[yellow]⚠[/yellow] Blocked by governance filter.")


@app.command()
def recall(
    query: str = typer.Argument(..., help="Search query"),
    limit: int = typer.Option(5, "--limit", "-l", help="Max results"),
    min_importance: float = typer.Option(0.0, "--min", help="Minimum importance"),
    category: str = typer.Option(None, "--category", "-c", help="Filter by category"),
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Recall memories matching a query."""
    mem = _get_memory(path)
    results = mem.recall(query=query, limit=limit, min_importance=min_importance, category=category)

    if not results:
        console.print("[dim]No memories found.[/dim]")
        return

    table = Table(title=f"Memories matching: {query}")
    table.add_column("ID", style="dim", width=12)
    table.add_column("Score", justify="right", width=6)
    table.add_column("Imp", justify="right", width=5)
    table.add_column("Layer", width=5)
    table.add_column("Cat", width=10)
    table.add_column("Text", overflow="fold")

    for item in results:
        table.add_row(
            item.id,
            f"{item.score:.2f}",
            f"{item.importance:.1f}",
            item.layer,
            item.category,
            item.text[:80],
        )
    console.print(table)


@app.command()
def stats(
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Show memory statistics."""
    mem = _get_memory(path)
    s = mem.stats()

    table = Table(title="Memory Stats")
    table.add_column("Layer", style="bold")
    table.add_column("Count", justify="right")

    table.add_row("L1 Hot", str(s["hot"]["count"]))
    table.add_row("L2 Warm", str(s["warm"]["count"]))
    table.add_row("L3 Cold", str(s["cold"]["count"]))
    table.add_row("[bold]Total[/bold]", f"[bold]{s['total']}[/bold]")

    console.print(table)


@app.command()
def cycle(
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Run lifecycle maintenance (promote, demote, expire, cleanup)."""
    mem = _get_memory(path)
    before = mem.stats()["total"]
    mem.cycle()
    after = mem.stats()["total"]
    diff = before - after
    console.print(f"[green]✓[/green] Cycle complete. {diff} memories cleaned.")


@app.command()
def clean(
    min_importance: float = typer.Option(0.3, "--min", help="Remove below this importance"),
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Remove low-importance and expired memories."""
    mem = _get_memory(path)
    before = mem.stats()["total"]
    mem.clean(min_importance=min_importance)
    after = mem.stats()["total"]
    console.print(f"[green]✓[/green] Cleaned {before - after} memories (threshold: {min_importance}).")


@app.command()
def forget(
    memory_id: str = typer.Argument(..., help="Memory ID to delete"),
    path: str = typer.Option("./memory_store", "--path", "-p", help="Storage path"),
):
    """Delete a specific memory by ID."""
    mem = _get_memory(path)
    if mem.forget(memory_id):
        console.print(f"[green]✓[/green] Deleted memory: {memory_id}")
    else:
        console.print(f"[red]✗[/red] Memory not found: {memory_id}")


if __name__ == "__main__":
    app()
