from src.matching import run_matching

if __name__ == "__main__":
    df = run_matching()
    print("✅ Matching complete. Sample:")
    print(df.head())
