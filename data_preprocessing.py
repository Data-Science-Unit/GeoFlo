import argparse
import yaml

import preprocessing.preprocessing as preprocessing


if __name__ == "__main__":
    # Set up argument parser for managing command-line inputs
    parser = argparse.ArgumentParser(description="Process configuration file")
    parser.add_argument('config_file', type=str,
                        help='Path to the configuration YAML file')
    
    # Parse the command-line arguments
    args = parser.parse_args()

    # with open(args.config_file, 'r') as file:
    #     config = yaml.safe_load(file)

    preprocessing.preprocess_geographic_data(args.config_file)