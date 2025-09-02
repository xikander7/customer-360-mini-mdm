from src.survivorship import apply_survivorship

if __name__ == "__main__":
    goldens = apply_survivorship()
    print("✅ Survivorship computed. Sample:")
    print(goldens.head())
    goldens.to_parquet("data/goldens.parquet", index=False)
