# Exploring U.S. Governors

This folder has a Jupyter notebook (`governors_gender_eda.ipynb`) where I explore **A Historical Dataset of U.S. Governors** from [Responsible Datasets in Context](https://www.responsible-datasets-in-context.com/posts/gubernatorial-bios/index.html).

The dataset has 2,486 governors of U.S. states and territories from 1775 to 2025. It was made by Sydney White, Theo Serlin, Neel Gupta, and Kenneth Scheve using biographies from the National Governors Association website.

## What the notebook does

1. Loads the dataset with Pandas
2. Explores it with `shape`, `info()`, `describe()`, and `value_counts()`
3. Makes an Altair scatter plot of each governor's first year in office and starting age, colored by gender, with tooltips showing their name and state
4. Checks the `gender` column and finds some governors who are coded with the wrong gender

## How to run it

1. Activate your virtual environment
2. Install the libraries:
   ```
   pip install pandas "altair[all]"
   ```
3. Open `governors_gender_eda.ipynb` in VS Code or Jupyter and select your virtual environment as the kernel
4. Run all cells

The notebook loads the data straight from GitHub, so you don't need to download anything.