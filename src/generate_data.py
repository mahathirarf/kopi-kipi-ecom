"""Generate the Kopi Kipi synthetic data world from config/kopikipi_config.yaml.

Run from the repository root:
    python -m src.generate_data

Planned outputs (Phase 1):
    data/raw/kopikipi_shopee_daily_sku.csv, kopikipi_tiktok_daily_sku.csv
    data/processed/kopikipi_shopee_daily.csv, kopikipi_tiktok_daily.csv
    data/processed/kopikipi_truth.csv
"""

from src.utils import load_config


def main() -> None:
    config = load_config()
    raise NotImplementedError(
        f"Data generator is built in Phase 1 (seed={config['seed']})."
    )


if __name__ == "__main__":
    main()
