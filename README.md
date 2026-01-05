# ConnectUAE Dashboard

This project is a Streamlit dashboard for visualizing telecommunications data for "Project B".

## Project Structure

- **`app.py`**: The main Streamlit application file. This is the entry point for the dashboard.
- **`data_generator.py`**: A Python script required to generate the dummy data (`subscribers.csv`, `usage_records.csv`, etc.). Not intended to be run manually on deployment, but can be run locally.
- **`requirements.txt`**: List of Python dependencies required to run the app.
- **`data/`**: (Auto-generated) Directory where CSV data files are stored.

## Local Setup

1. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the App**:
   ```bash
   streamlit run app.py
   ```
   *Note: On the first run, the app will automatically detect if data is missing and run `data_generator.py` to create the `data/` folder and CSV files.*

## Deployment (Streamlit Cloud via GitHub)

1. **Push to GitHub**:
   Ensure the following files are in your repository root:
   - `app.py`
   - `requirements.txt`
   - `data_generator.py`

2. **Deploy**:
   - Go to [Streamlit Cloud](https://streamlit.io/cloud).
   - specificy the repository and branch.
   - Set "Main file path" to `app.py`.
   - Click "Deploy".

The app is designed to auto-generate the necessary data in the cloud environment if it's not committed to the repository, ensuring a smooth deployment.
