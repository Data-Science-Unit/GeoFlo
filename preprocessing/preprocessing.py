from preprocessing import move_gee_exports as mv_gee


def preprocess_geographic_data(config):
    """
    Main function to preprocess geographic data including land cover, Landsat, and nighttime light data.
    
    Parameters:
    config (dict): Configuration dictionary containing preprocessing parameters and directory paths.
    """
    print("-------------------STARTING PROCESSING-------------------------")

    print("Moving google earth engine files to appropriate folders")

    mv_gee.oragnise_gee_export_files(config)

    print("All files moved to required destinations.")

    print("-------------------PROCESSING COMPLETE-------------------------")
