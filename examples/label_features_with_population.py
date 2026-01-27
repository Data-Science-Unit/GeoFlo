import pandas as pd
import numpy as np
import argparse
import yaml


def read_population_data(population_dir, admin_level, original_admin_code_column):
    """
    Read and process the population data from a CSV file.

    Parameters:
        population_dir (str): Path to the population CSV file.
        admin_level (int): Admin level for filtering columns.
        original_admin_code_column (str): The column in population CSV with admin codes.

    Returns:
        DataFrame: Processed population data with logarithmic population values.
    """
    # Read CSV file into DataFrame
    # Try reading with UTF-8 first, fallback to latin-1 if it fails
    try:
        population_df = pd.read_csv(population_dir, encoding="utf-8-sig")
    except UnicodeDecodeError:
        print(f"UTF-8 decoding failed, trying latin-1 encoding...")
        population_df = pd.read_csv(population_dir, encoding="latin-1")

    # Clean the 'T_TL' column
    population_df["T_TL"] = population_df["T_TL"].replace(r"[^\d.]+", "", regex=True)
    population_df["T_TL"] = pd.to_numeric(population_df["T_TL"], errors="coerce")
    population_df["T_TL"] = population_df["T_TL"].fillna(0)

    # Standardize column name for admin code
    new_admin_code_column = f"ADM{admin_level}_PCODE"
    population_df = population_df.rename(
        columns={original_admin_code_column: new_admin_code_column}
    )

    # Select relevant columns (only code + population)
    total_pop_df = population_df.loc[:, [new_admin_code_column, "T_TL"]]

    # Calculate log(1 + pop) for modeling purposes
    total_pop_df["log_plus_one_pop"] = np.log(total_pop_df["T_TL"] + 1)

    return total_pop_df


def label_features_df(gis_features_dir, admin_pop_df, admin_level, output_fpath):
    """
    Label GIS features with population data and save to a CSV file.
    """
    # Read GIS features from CSV
    gis_features_df = pd.read_csv(gis_features_dir)

    # Merge GIS features with population data (only using code column)
    labelled_features = pd.merge(
        gis_features_df,
        admin_pop_df,
        on=[f"ADM{admin_level}_PCODE"],
        how="outer",
    )

    # Save the merged DataFrame to a CSV file
    labelled_features.to_csv(output_fpath, index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Process a configuration YAML file")
    parser.add_argument("config_file", type=str, help="Path to the configuration YAML file")

    args = parser.parse_args()

    # Load configuration
    with open(args.config_file, "r") as file:
        config = yaml.safe_load(file)

    gis_features_dir = config["features_csv"]
    population_data_dir = config["population_csv"]
    admin_level = config["admin_level"]
    code_col = config["admin_code_column"]  # now only need this
    output_fpath = config["output_fpath"]

    print("---------------Labelling Feature Data---------------")
    print(f"Processing population data for admin level {admin_level}")
    admin_pop_df = read_population_data(population_data_dir, admin_level, code_col)

    print(f"Labelling admin level {admin_level} codes with population values...")
    label_features_df(gis_features_dir, admin_pop_df, admin_level, output_fpath)
    print("---------------Labelling Complete!---------------")
