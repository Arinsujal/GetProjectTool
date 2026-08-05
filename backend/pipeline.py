#!/usr/bin/env python3
"""
GetProject CLI Runner.
Usage: python -m backend.pipeline [--city CITY] [--country COUNTRY_CODE] [--count N] [--min-score SCORE]
"""
import argparse
import sys
import logging
from backend.agents.orchestrator import run_pipeline
from backend.tools.country_config import TARGET_COUNTRIES

# Configure logging
import sys
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("getproject")


def main():
    parser = argparse.ArgumentParser(description="GetProject Lead Generation Pipeline")
    parser.add_argument(
        "--city",
        type=str,
        help="Target city (default: random from config)",
    )
    parser.add_argument(
        "--country",
        type=str,
        choices=list(TARGET_COUNTRIES.keys()),
        help="Target country code (default: random from config)",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=20,
        help="Number of leads to retrieve (default: 20)",
    )
    parser.add_argument(
        "--min-score",
        type=float,
        default=60.0,
        help="Minimum opportunity score required to output (0-100, default: 60)",
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("🎯 GETPROJECT — AI MULTI-AGENT LEAD GENERATION PIPELINE")
    print("=" * 60)

    try:
        result = run_pipeline(
            city=args.city,
            country_code=args.country,
            count=args.count,
            min_score=args.min_score,
        )

        print("\n" + "=" * 60)
        print("✅ PIPELINE RUN COMPLETE!")
        print(f"   Run ID:       {result['run_id']}")
        print(f"   Status:       {result['status'].upper()}")
        print(f"   Leads Found:  {len(result['leads'])}")
        print(f"   CSV Exported: {result['csv_path']}")
        if result.get("errors"):
            print("\n   Errors encountered:")
            for err in result["errors"]:
                print(f"   - {err}")
        print("=" * 60 + "\n")

    except KeyboardInterrupt:
        print("\n🛑 Pipeline run cancelled by user.")
        sys.exit(1)
    except Exception as e:
        logger.error("Pipeline run failed: %s", e, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
