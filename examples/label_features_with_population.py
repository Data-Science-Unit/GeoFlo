import pandas as pd
import numpy as np
import argparse
import yaml

def read_population_data(population_dir, admin_level):
    """
    Read and process the population data from a CSV file.
    
    Parameters:
        population_dir (str): Path to the population CSV file.
        admin_level (int): Admin level for filtering columns.

    Returns:
        DataFrame: Processed population data with logarithmic population values.
    """
    # Read CSV file into DataFrame
    population_df = pd.read_csv(population_dir, encoding="latin-1")
    
    # Select relevant columns based on admin level
    total_pop_df = population_df.loc[:, [f"ADM{admin_level}_PT", f"ADM{admin_level}_PCODE", "T_TL"]]
    
    # Fill NaNs with zeros in the 'T_TL' column
    total_pop_df['T_TL'] = total_pop_df['T_TL'].fillna(0)
    
    # Calculate the logarithm of the population, adding 1 to avoid log(0)
    total_pop_df['log_plus_one_pop'] = np.log(total_pop_df['T_TL'] + 1)

    return total_pop_df

def label_features_df(gis_features_dir, admin_pop_df, admin_level, output_fpath):
    """
    Label GIS features with population data and save to a CSV file.
    
    Parameters:
        gis_features_dir (str): Path to the GIS features CSV file.
        admin_pop_df (DataFrame): DataFrame with population data.
        admin_level (int): Admin level for merging data.
        output_fpath (str): Path to save the labelled features CSV.
    """
    # Read GIS features from CSV
    gis_features_df = pd.read_csv(gis_features_dir)

    # Merge GIS features with population data
    labelled_features = pd.merge(
        gis_features_df, admin_pop_df,
        on=[f"ADM{admin_level}_PT", f"ADM{admin_level}_PCODE"],
        how='outer'
    )
    
    # Save the merged DataFrame to a CSV file
    labelled_features.to_csv(output_fpath, index=False)

if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process a configuration YAML file")
    parser.add_argument('config_file', type=str,
                        help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    # Load configuration from YAML file
    with open(args.config_file, 'r') as file:
        config = yaml.safe_load(file)

    # Extract configuration settings
    gis_features_dir = config['features_csv']
    population_data_dir = config['population_csv']
    admin_level = config['admin_level']
    output_fpath = config['output_fpath']

    # Process population data
    admin_pop_df = read_population_data(population_data_dir, admin_level)

    # Label and save features data
    label_features_df(gis_features_dir, admin_pop_df, admin_level, output_fpath)