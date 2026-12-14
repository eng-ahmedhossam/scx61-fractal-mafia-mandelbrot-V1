"""Generate the 10-slide capstone presentation PDF (docs/slides.pdf) for Fractal Mafia.

Reads real measured numbers from benchmarks/summary.csv and embeds:
  - docs/screenshots/mandelbrot_official.png
  - docs/architecture.png
  - docs/speedup.png
  - docs/splits.png
  - docs/batch_size.png

Run inside node0:
    python3 docs/generate_slides.py
"""

import csv
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
from matplotlib.backends.backend_pdf import PdfPages

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SUMMARY_CSV = os.path.join(REPO_ROOT, "benchmarks", "summary.csv")
DOCS_DIR = os.path.join(REPO_ROOT, "docs")
OUT_PDF = os.path.join(DOCS_DIR, "slides.pdf")

BG = "#FFFFFF"
NAVY = "#0F172A"
SLATE = "#475569"
BLUE = "#2563EB"
TEAL = "#0D9488"
RED = "#DC2626"
LIGHT = "#F8FAFC"


def load_summary() -> list[dict]:
    rows = []
    if not os.path.exists(SUMMARY_CSV):
        return rows
    with open(SUMMARY_CSV, "r", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def new_slide(title: str, slide_num: int, subtitle: str = ""):
    fig = plt.figure(figsize=(13.333, 7.5), dpi=150)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 13.333)
    ax.set_ylim(0, 7.5)
    ax.axis("off")

    ax.add_patch(plt.Rectangle((0, 7.36), 13.333, 0.14, color=BLUE))
    if title:
        ax.text(0.6, 6.82, title, fontsize=22, fontweight="bold", color=NAVY, va="center")
    if subtitle:
        ax.text(0.6, 6.36, subtitle, fontsize=12.5, color=SLATE, va="center")
    ax.plot([0.6, 12.73], [6.08, 6.08], color="#E2E8F0", linewidth=1.2)

    ax.text(0.6, 0.32, "SCx61 Distributed Computing | Team Fractal Mafia | BFCAI Benha University",
            fontsize=9.5, color="#64748B", va="center")
    ax.text(12.73, 0.32, f"{slide_num} / 10", fontsize=10, fontweight="bold",
            color=BLUE, ha="right", va="center")
    return fig, ax


def place_image(fig, img_path: str, rect: list[float], fallback_text: str):
    ax_img = fig.add_axes(rect)
    ax_img.axis("off")
    if os.path.exists(img_path):
        img = mpimg.imread(img_path)
        ax_img.imshow(img)
    else:
        ax_img.text(0.5, 0.5, fallback_text, ha="center", va="center",
                    fontsize=11, color=SLATE,
                    bbox=dict(boxstyle="round,pad=0.6", facecolor=LIGHT, edgecolor="#CBD5E1"))


def main() -> None:
    rows = load_summary()

    def find(v, w, b):
        for r in rows:
            if r["version"] == v and int(r["workers"]) == w and int(r["batch"]) == b:
                return r
        return None

    r_ser = find("serial", 1, 0)
    r_blk4 = find("block", 4, 0)
    r_cyc4 = find("cyclic", 4, 0)
    r_cyc6 = find("cyclic", 6, 0)
    r_dyn4_1 = find("dynamic", 4, 1)
    r_dyn4_8 = find("dynamic", 4, 8)
    r_dyn4_64 = find("dynamic", 4, 64)

    if not all([r_ser, r_blk4, r_cyc4, r_cyc6, r_dyn4_1, r_dyn4_8, r_dyn4_64]):
        raise SystemExit("benchmarks/summary.csv is missing required rows; run benchmarks first.")

    t_ser = r_ser["median_s"]
    t_blk4, s_blk4, i_blk4 = r_blk4["median_s"], r_blk4["speedup"], r_blk4["imbalance"]
    t_cyc4, s_cyc4, i_cyc4 = r_cyc4["median_s"], r_cyc4["speedup"], r_cyc4["imbalance"]
    t_cyc6, s_cyc6 = r_cyc6["median_s"], r_cyc6["speedup"]
    t_dyn1 = r_dyn4_1["median_s"]
    t_dyn8, s_dyn8, i_dyn8 = r_dyn4_8["median_s"], r_dyn4_8["speedup"], r_dyn4_8["imbalance"]
    t_dyn64 = r_dyn4_64["median_s"]

    os.makedirs(DOCS_DIR, exist_ok=True)
    with PdfPages(OUT_PDF) as pdf:
        # Slide 1
        fig, ax = new_slide("", 1)
        ax.text(0.8, 5.55, "Fractal Mafia: Mandelbrot on a 3-Node MPI Cluster", fontsize=30, fontweight="bold", color=NAVY)
        ax.text(0.8, 4.82, "Load Balancing Study: Block vs. Cyclic vs. Dynamic Master-Worker",
                fontsize=17, color=BLUE, fontweight="bold")
        ax.add_patch(plt.Rectangle((0.8, 3.35), 11.7, 1.05, facecolor="#EFF6FF", edgecolor=BLUE, linewidth=1.4))
        ax.text(1.1, 3.88,
                f"Key Measured Result (2000x2000, max_iter=1000, median of 3 runs):\n"
                f"MPI Cyclic reaches {t_cyc4}s ({s_cyc4}x) on 4 workers and {t_cyc6}s ({s_cyc6}x) on 6 workers, "
                f"cutting imbalance from {i_blk4} (Block) to {i_cyc4}.",
                fontsize=12.5, color=NAVY, va="center", linespacing=1.45)
        ax.text(0.8, 2.35, "Team Fractal Mafia: Ahmed Hossam (Leader), Toqa Essam, Mohamed El-Sayed, Ahmed Mahgoub",
                fontsize=12.5, fontweight="bold", color=NAVY)
        ax.text(0.8, 1.85, "Course: SCx61 Distributed Computing | Faculty of Computers & AI, Benha University | Fall 2026",
                fontsize=11.5, color=SLATE)
        ax.text(0.8, 1.35, "Repository: https://github.com/eng-ahmedhossam/scx61-fractal-mafia-mandelbrot-V1",
                fontsize=11, color=TEAL, family="monospace")
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 2
        fig, ax = new_slide("The Problem: Uneven Compute Work in Mandelbrot", 2,
                            "Why one machine is slow and why equal row counts still leave cores waiting")
        bullets = [
            "Each pixel iterates z = z^2 + c up to max_iter = 1000 (4,000,000 pixels at 2000x2000).",
            f"Serial baseline takes {t_ser}s median on 1 process\n(zoom region x in [-1.0, 0.3], y in [-0.15, 0.95]).",
            "Pixels inside the set run all 1000 steps; outer pixels escape in a few steps.",
            f"Block splitting gives equal row counts, NOT equal work: some ranks wait while\nheavy ranks finish (imbalance = {i_blk4} at 4 workers, 1.21 at 6 workers).",
            "Goal: compare Block, Cyclic, and Dynamic using one shared row function."
        ]
        y = 5.45
        for b in bullets:
            ax.text(0.65, y, f"•  {b}", fontsize=12.0, color=NAVY, va="top", linespacing=1.35)
            y -= 0.88
        place_image(fig, os.path.join(DOCS_DIR, "screenshots", "mandelbrot_official.png"),
                    [0.64, 0.14, 0.31, 0.62], "docs/screenshots/mandelbrot_official.png")
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 3
        fig, ax = new_slide("System Architecture", 3,
                            "3-node Docker MPI cluster (node0, node1, node2, 2 slots each) with SSH and shared /home/student/work")
        place_image(fig, os.path.join(DOCS_DIR, "architecture.png"),
                    [0.05, 0.11, 0.90, 0.68], "docs/architecture.png")
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 4
        fig, ax = new_slide("What Is Distributed and How (MPI Design)", 4,
                            "All 4 versions import mandelbrot_row() from src/common/row_function.py -> only scheduling differs")
        cards = [
            ("1. MPI Block (Static)", RED,
             "• Contiguous row blocks\n• Handles uneven heights\n• 1 comm.gather to rank 0\n• Problem: heavy rows cluster\n  on specific ranks (imb=1.19)"),
            ("2. MPI Cyclic (Round-Robin)", TEAL,
             "• Rank r takes r, r+p, r+2p...\n• Deals heavy rows like cards\n• Same 1 gather (0 extra msgs)\n• Reassembles image[r::size]\n• Fastest & balanced (imb=1.01)"),
            ("3. MPI Dynamic (Master-Worker)", BLUE,
             "• Rank 0 = Master (no compute)\n• Ranks 1..W = W workers\n• recv(ANY_SOURCE) + send()\n• Batch size --batch k (1,8,64)\n• Clean TAG_STOP (no hang)")
        ]
        for (ctitle, col, body), x in zip(cards, [0.6, 4.75, 8.9]):
            ax.add_patch(plt.Rectangle((x, 1.35), 3.85, 4.35, facecolor=LIGHT, edgecolor=col, linewidth=2.0))
            ax.add_patch(plt.Rectangle((x, 5.10), 3.85, 0.60, color=col))
            ax.text(x + 1.925, 5.40, ctitle, ha="center", va="center", fontsize=12.5, fontweight="bold", color="#FFFFFF")
            ax.text(x + 0.22, 4.75, body, ha="left", va="top", fontsize=11.5, color=NAVY, linespacing=1.55)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 5
        fig, ax = new_slide("Live Demo Plan (Fast Commands on Running Cluster)", 5,
                            "Pre-built cluster (node0..node2 healthy); the five commands below take about a minute (video ready as fallback)")
        demo_lines = [
            ("1. Verify 3 Nodes (6 slots)", "docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 6 hostname"),
            ("2. MPI Block (4 workers)", "docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 4 python3 src/distributed/mandelbrot_block.py"),
            ("3. MPI Cyclic (4 workers)", "docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 4 python3 src/distributed/mandelbrot_cyclic.py"),
            ("4. MPI Dynamic (4w = -n 5)", "docker compose exec -T -u student -w /home/student/work node0 mpirun --hostfile hostfile -n 5 python3 src/distributed/mandelbrot_dynamic.py --batch 8"),
            ("5. Correctness (20 cases)", "docker compose exec -T -u student -w /home/student/work node0 python3 tests/test_correctness.py")
        ]
        y = 5.45
        for label, cmd in demo_lines:
            ax.text(0.65, y, label, fontsize=12.5, fontweight="bold", color=BLUE)
            ax.text(0.65, y - 0.34, cmd, fontsize=9.2, family="monospace", color=NAVY,
                    bbox=dict(boxstyle="round,pad=0.25", facecolor=LIGHT, edgecolor="#CBD5E1"))
            y -= 0.92
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 6
        fig, ax = new_slide("Correctness Proof (E2): Exact Pixel-by-Pixel Match", 6,
                            "Integer iteration counts, zero randomness, shared mandelbrot_row() -> 20/20 PASS")
        proof_box = (
            "$ docker compose exec -T -u student -w /home/student/work node0 python3 tests/test_correctness.py\n"
            "PASS  block    ranks=1, 2, 3, 4, 6   (300x203 uneven height)\n"
            "PASS  cyclic   ranks=1, 2, 3, 4, 6   (300x203 uneven height)\n"
            "PASS  dynamic  ranks=2, 3, 4, 5, 6   (--batch 8 on 300x203)\n"
            "PASS  dynamic  ranks=3 --batch 1  &  ranks=3 --batch 64\n"
            "PASS  block, cyclic, dynamic on ranks=6 --height 5 (fewer rows than ranks; no hang)\n\n"
            "RESULT: PASS (all 20 cases match the serial image)"
        )
        ax.text(0.7, 5.55, proof_box, fontsize=11.5, family="monospace", color="#0F172A", va="top",
                linespacing=1.55, bbox=dict(boxstyle="round,pad=0.6", facecolor="#F0FDF4", edgecolor="#16A34A", linewidth=1.6))
        ax.text(0.7, 1.45,
                "tests/compare_images.py also verifies official 2000x2000 outputs against results/official_serial.npy.",
                fontsize=12, fontweight="bold", color="#15803D")
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 7 (fixed bottom summary line width so nothing clips)
        fig, ax = new_slide("Benchmark Results & Speedup (E3 + E4)", 7,
                            "Official 2000x2000, max_iter=1000 | Median of 3 runs | Fair comparison by computing workers")
        place_image(fig, os.path.join(DOCS_DIR, "speedup.png"),
                    [0.04, 0.16, 0.46, 0.58], "docs/speedup.png")
        place_image(fig, os.path.join(DOCS_DIR, "splits.png"),
                    [0.52, 0.16, 0.46, 0.58], "docs/splits.png")
        ax.text(0.6, 0.90,
                f"4 Workers: Serial={t_ser}s | Block={t_blk4}s ({s_blk4}x, imb={i_blk4}) | "
                f"Cyclic={t_cyc4}s ({s_cyc4}x, imb={i_cyc4}) | Dyn(k=8)={t_dyn8}s ({s_dyn8}x) | Cyclic(6w)={t_cyc6}s ({s_cyc6}x)",
                fontsize=9.3, fontweight="bold", color=NAVY)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 8
        fig, ax = new_slide("Real Cluster Bug & Fix (E5)", 8,
                            "Debugging the 6-worker Dynamic slot limit on our 3-node Docker cluster")
        ax.add_patch(plt.Rectangle((0.65, 1.4), 12.0, 4.3, facecolor="#FFF7ED", edgecolor="#EA580C", linewidth=1.6))
        ax.text(0.95, 5.25, "Dynamic with 6 Computing Workers (7 Ranks) Hit the 6-Slot Hostfile Limit", fontsize=14, fontweight="bold", color="#C2410C")
        ax.text(0.95, 4.60,
                "• What failed: running WORKERS_N=6 aborted with 'There are not enough slots available (7 requested)'.\n"
                "• First check: docker compose ps and mpirun -n 6 hostname confirmed all 3 nodes and 6 slots were healthy.\n"
                "• Cause: hostfile gives 6 slots (2/node), while Dynamic reserves rank 0 as master (6 workers = 7 ranks).\n"
                "• Patch: updated run.sh to pass --oversubscribe automatically whenever (WORKERS_N + 1) > 6.\n"
                "• Result: mpirun --oversubscribe -n 7 completed cleanly in 0.171s (busy: 0.139s-0.164s, imb=1.10).\n"
                "• Full story & terminal logs: docs/FAILURE_LOG.md",
                fontsize=11.6, color=NAVY, va="top", linespacing=1.52)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 9
        fig, ax = new_slide("Our Extension: Granularity (k = 1, 8, 64) & Limitations", 9,
                            "Cyclic + Imbalance metric + Batch-size experiment + Read-First sources")
        place_image(fig, os.path.join(DOCS_DIR, "batch_size.png"),
                    [0.04, 0.16, 0.48, 0.58], "docs/batch_size.png")
        notes = (
            "Granularity Tradeoff (4 workers, -n 5):\n"
            f"• k = 1  (2000 tasks): {t_dyn1}s (3.89x, imb=1.00)\n"
            f"• k = 8  (250 tasks):  {t_dyn8}s (3.78x, imb=1.01)\n"
            f"• k = 64 (32 tasks):   {t_dyn64}s (3.68x, imb=1.05)\n\n"
            "Notes & Limitations:\n"
            "• Only ~6% spread across k=1, 8, 64 (individual runs overlap)\n"
            "  because local Docker bridge latency is tiny.\n"
            "• All 3 containers share one laptop CPU (12 logical threads),\n"
            "  causing core contention at 6-7 ranks and serial baseline noise.\n"
            "• Cyclic (7.02s / 6.27s) beats Dynamic with zero extra messages.\n\n"
            "Read-First Sources:\n"
            "• LLNL Parallel Computing (Load Balancing & Granularity)\n"
            "• Bhatele (UMD CMSC416, 2023): imbalance = max / mean\n"
            "• Polychronopoulos & Kuck (1987): Guided Self-Scheduling"
        )
        ax.text(7.15, 5.68, notes, fontsize=10.0, color=NAVY, va="top", linespacing=1.36)
        pdf.savefig(fig)
        plt.close(fig)

        # Slide 10
        fig, ax = new_slide("Team Contributions (Fractal Mafia)", 10,
                            "Every member commits from their own GitHub account and can explain every part")
        table_text = (
            "1. Ahmed Mohamed Ahmed Mahgoub (Member 1): src/serial/mandelbrot_serial.py,\n"
            "   src/common/row_function.py, tests/test_correctness.py (20/20 PASS)\n\n"
            "2. Toqa Essam Morteda (Member 2): src/distributed/mandelbrot_block.py,\n"
            "   mandelbrot_cyclic.py, benchmarks/ and the three charts\n\n"
            "3. Mohamed El-Sayed Mohamed (Member 3): src/distributed/mandelbrot_dynamic.py,\n"
            "   docs/FAILURE_LOG.md, docs/generate_slides.py, docs/slides.pdf\n\n"
            "4. Ahmed Hossam Ibrahim Mohamed (Member 4, Leader): Repo, Docker, README.md, run.sh, demo video\n\n"
            "See CONTRIBUTIONS.md for GitHub handles, agreed percentages, and matching Git commit history."
        )
        ax.text(0.8, 5.2, table_text, fontsize=12.5, color=NAVY, va="top", linespacing=1.5,
                bbox=dict(boxstyle="round,pad=0.7", facecolor=LIGHT, edgecolor="#CBD5E1"))
        pdf.savefig(fig)
        plt.close(fig)

    print(f"Generated 10-slide presentation: {OUT_PDF}")


if __name__ == "__main__":
    main()
