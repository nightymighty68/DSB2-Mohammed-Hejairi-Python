import pandas as pd


def skew_calc(df):
    """
    Diagnoses skewness for every numeric column in a DataFrame and recommends a transformation based on the column's skewness and
    minimum value. Binary, encoded, and ID columns are excluded, since skewness isn't a meaningful for them.
    It returns a DataFrame with the following columns:
    Feature, Skewness, Degree, Direction, Recommended Transformation
    """
    # Your code here 
    results = []

    # Only look at number columns.
    numeric_df = df.select_dtypes(include="number")

    for col in numeric_df.columns:

        column_values = numeric_df[col].dropna()

        if column_values.nunique() <= 2:
            continue

        skew_score = column_values.skew()
        min_value = column_values.min()

        if skew_score > 0:
            direction = "Right"
        else:
            direction = "Left"

        abs_skew = abs(skew_score)

        if abs_skew < 0.5:
            degree = "Normal (Symmetrical)"
        elif abs_skew < 1:
            degree = "Moderate"
        else:
            degree = "High"

        if degree == "Normal (Symmetrical)":
            recommendation = "None"
        elif min_value < 0:
            recommendation = "Yeo-Johnson"
        elif min_value == 0:
            recommendation = "Log Plus One"
        else:
            recommendation = "Box-Cox"

        row = {
            "Feature": col,
            "Skewness": skew_score,
            "Degree": degree,
            "Direction": direction,
            "Recommended Transformation": recommendation,
        }
        results.append(row)

    skew_table = pd.DataFrame(results)
    return skew_table
