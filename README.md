# Report Automation Tool

This project automates the report generation process. It consolidates data from various sources, cleans data, performs lookups, and generates formatted reports in Excel and PDF formats for distribution.

**Disclaimer:** This repository contains a *desensitized* version of the original code.  All database credentials, table names, schema names, and internal URLs have been replaced with generic placeholders to protect sensitive information. This version is intended for demonstration and educational purposes only and may not be fully functional without proper configuration and replacement of the placeholders with valid values.

## Table of Contents

-   [Intro](#intro)
-   [Description](#description)
-   [Audience](#audience)
-   [Usage Instructions](#usage-instructions)
-   [Data Flow Overview](#data-flow-overview)
-   [FAQ](#faq)
-   [How to Contribute](#how-to-contribute)
-   [Contacts for support](#contacts-for-support)
-   [Known Issues](#known-issues)
-   [Planned Enhancements](#planned-enhancements)
-   [Owner](#owner)

## Description

This project automates the generation and distribution of reports.  It integrates live data lookups from a database, removing the need for manual local lookup files.

## Audience

The primary users are data analysts, report consumers, and operations team members responsible for reviewing specific data points. Stakeholders involved in validation workflows may also review these reports.

## Usage Instructions

-   Upload raw data files (e.g., CSV, Excel) through the web interface.
-   Enter a filename when prompted.
-   Click "Generate Report."
-   Output files (`.xlsx` and `.pdf`) are generated.

### **Important: Before running locally:**

### **Initial Setup Instructions**

1.  **Create a virtual environment (recommended):**

    ```bash
    python3 -m venv .venv --upgrade-deps
    source .venv/bin/activate
    ```

2.  **Install project requirements:**

    ```bash
    pip install -r requirements.txt
    ```

3.  **Database Credentials:**

    -   Ensure you have database credentials configured either via environment variables or your local credential manager.
    -   Consult your database provider's documentation for setting up authentication.

4.  **Running the application locally:**

    ```bash
    python app/app.py
    ```

    If port 8050 is already in use, see FAQ for instructions on how to resolve port conflicts.

### Running Locally (Full Setup)

1.  Clone the repository:

    ```bash
    git clone <your-repo-url>
    cd report-automation-tool
    ```

2.  Create and activate the virtual environment:

    ```bash
    python3 -m venv .venv --upgrade-deps
    source .venv/bin/activate
    ```

3.  Install dependencies:

    ```bash
    pip install -r requirements.txt
    ```

4.  Set up database credentials if not already configured.

5.  Configuration File Setup:

    On first run, the application will prompt you to enter:

    -   `DATABASE_USER` (your database username)
    -   `DATABASE_PASSWORD` (your database password)

    This information is stored locally in a configuration file for future runs.  **Note:** Never commit this file to a public repository. Use secure secrets management in production.

6.  Run the application:

    ```bash
    python -m app.app
    ```

    (Running with `-m` allows proper imports.)

7.  If port 8050 is in use, see FAQ for port conflict resolution.

## Data Flow Overview

![App Screenshot](assets/current_app_ui.png)

-   **Input:** Data files (manual upload via app or input folder).
-   **Process:**
    -   Clean data.
    -   Extract relevant codes.
    -   Create a temporary table in the database with extracted codes.
    -   Join against a database table to retrieve additional information.
    -   Format report output.
-   **Output:** Cleaned Excel and PDF reports ready for review.

## FAQ

**Q: What if the file doesn’t process?**

A: Ensure it's a valid file format (e.g., `.xlsx`, `.csv`) and contains the expected columns.

**Q: Where does the data mapping come from?**

A: Data is pulled dynamically from a database during report processing.

**Q: What if I get an error saying "Port 8050 is already in use"?**

A: This means another process is using that port. You can either change the port number in `app.py` by modifying:

```python
if __name__ == "__main__":
    app.run(debug=True, port=8051)
