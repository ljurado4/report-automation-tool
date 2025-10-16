import base64
import io
import re
import os
import json
import tempfile
import numpy as np
import pandas as pd
from dash import Dash, Input, Output, State, dcc, html, dash_table
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils.dataframe import dataframe_to_rows
from xhtml2pdf import pisa
from datetime import datetime
import types
from connecting_snowflake.app_sf import CustomError, get_snowflake_connection_batch, get_snowflake_connection_user, read_data, var

from dotenv import load_dotenv
load_dotenv()
print("⚠ Loaded environment variables from .env file for local run")

# Prompt for Snowflake AUTH_TOKEN if not set in environment
import getpass
if os.getenv("AUTH_TOKEN") is None:
    auth_token = getpass.getpass("Enter your Snowflake AUTH_TOKEN (input hidden): ")
    os.environ["AUTH_TOKEN"] = auth_token


original_read_data = read_data

def patched_read_data(query, logged_user):
    # In a real application, the logged-in user would be determined through authentication.
    print(f'In patched_read_data, logged user DSID: {logged_user}')
    con = None
    try:
        # Load user credentials from environment variables only
        # NEVER commit these to a public repository!  Use secure secrets management.
        db_user = os.getenv("DB_USER")  # Replace "SNOWFLAKE_USER_EMAIL"
        db_account = os.getenv("DB_ACCOUNT")  # Replace "SNOWFLAKE_ENV_ACCOUNT"
        db_password = os.getenv("DB_PASSWORD")  # Replace "USER_APPLE_CONNECT"

        if not all([db_user, db_account, db_password]):
            raise Exception("Missing required database credentials. Please set environment variables.")

        os.environ["SNOWFLAKE_USER_EMAIL"] = db_user
        os.environ["SNOWFLAKE_ENV_ACCOUNT"] = db_account
        os.environ["USER_APPLE_CONNECT"] = db_password

        print("    |_ Establishing Snowflake connection")
        con = get_snowflake_connection_batch(logged_user) if var == 'ext' else get_snowflake_connection_user(logged_user)
        print('    |_ Connection to Snowflake established')
    except Exception as e:
        print(f'    |_ Error while connecting to Snowflake due to error-> {e}')
        return {"error": f"Database connection failed: {e}"}

    try:
        cs = con.cursor()
        if isinstance(query, dict):
            results_dict = {}
            for key, value in query.items():
                print(f"    |_ Processing query for {key}")
                query_start_time = datetime.now()
                cs.execute(value)
                query_duration = datetime.now() - query_start_time
                print(f"        |_ Read query finished executing {key} in {query_duration}")

                if value.strip().lower().startswith("select"):
                    print("        |_ Fetching results into pandas DataFrame")
                    results_dict[key] = cs.fetch_pandas_all()
                else:
                    results_dict[key] = None
            con.close()
            return results_dict
        else:
            cs.execute(query)
            if query.strip().lower().startswith("select"):
                df = cs.fetch_pandas_all()
            else:
                df = None
            con.close()
            return df
    except Exception as err:
        print(f'    |_ Error while reading from Database due -> {err}')
        raise CustomError(err)

# Override original read_data with patched version
read_data = types.FunctionType(patched_read_data.__code__, globals())

app = Dash(__name__)
server = app.server
app.title = "SSCO Report Processor"

app.layout = html.Div([
    html.Div([
        html.H2(
            "SSCO Report Cleaner & Summary Generator",
            style={
                "textAlign": "center",
                "marginBottom": "30px",
            }
        ),
# running=[(Output('download-btn', 'disabled'), True, False)] disbale the buttons , maybe show nam,e of fiels uploaded and a way to replace it in case incorrect was uploaded
        html.Div([
            html.H4("Upload Raw Report Excel File", style={"marginBottom": "8px"}),
            dcc.Upload(
                id='upload-report',
                children=html.Div(['Drag and Drop or Select Report File']),
                style={
                    'width': '100%',
                    'height': '60px',
                    'lineHeight': '60px',
                    'borderWidth': '1px',
                    'borderStyle': 'dashed',
                    'borderRadius': '12px',
                    'textAlign': 'center',
                    'marginBottom': '20px',
                    'backgroundColor': '#f5f5f7',
                    'cursor': 'pointer',
                    'fontSize': '16px',
                    'fontFamily': '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif',
                    'color': '#333',
                    'boxShadow': '0 1px 2px rgba(0,0,0,0.04)'
                },
                multiple=False
            ),
            html.Div(id='upload-status', style={"marginTop": "10px", "color": "#28a745", "fontWeight": "bold"})
        ]),


        html.Div([
            html.Label("Enter filename (no extension):"),
            dcc.Input(
                id='filename-input',
                type='text',
                placeholder='e.g. cleaned_report',
                debounce=True,
                style={
                    "padding": "10px",
                    "fontSize": "16px",
                    "borderRadius": "8px",
                    "border": "1px solid #ccc",
                    "marginBottom": "20px",
                    "width": "100%"
                }
            )
        ]),

        html.Button(
            "Generate Report",
            id="generate-report",
            n_clicks=0,
            style={
                "backgroundColor": "#f5f5f7",
                "color": "#222",
                "padding": "12px 28px",
                "border": "1px solid #d1d1d6",
                "borderRadius": "10px",
                "fontSize": "16px",
                "cursor": "pointer",
                "boxShadow": "0 2px 6px rgba(0,0,0,0.07)",
                "margin": "20px 0",
                "fontFamily": "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
                "transition": "background 0.2s"
            }
        ),

        html.Div(id="output-table"),
        dcc.Download(id="download-report"),
        dcc.Download(id="download-pdf")
    ], style={
        "backgroundColor": "white",
        "borderRadius": "18px",
        "boxShadow": "0 6px 24px rgba(0, 0, 0, 0.09)",
        "padding": "40px",
        "margin": "50px auto",
        "maxWidth": "700px",
        "fontFamily": "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
    })
], style={
    "fontFamily": "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
    "backgroundColor": "#f2f2f7",
    "display": "flex",
    "justifyContent": "center",
    "alignItems": "center",
    "minHeight": "100vh"
})

@app.callback(
    Output("upload-status", "children"),
    Input("upload-report", "contents"),
)
def update_upload_status(report_contents):
    if report_contents:
        return "✅ Report file uploaded."
    return ""

def read_excel_with_chunks(file_path):
    """
    Reads an Excel file with multiple data chunks, handling non-header rows and empty rows.

    Args:
        file_path: Path to the Excel file or file-like object.

    Returns:
        A pandas DataFrame containing the cleaned and combined data.
    """
    all_data = []
    chunks = pd.read_excel(file_path, header=None, sheet_name=0)  # Read without headers
    split_indices = chunks[chunks.isnull().all(axis=1)].index.tolist()
    start = 0
    for end in split_indices:
        chunk = chunks.iloc[start:end]
        if chunk.shape[0] <= 2:
            start = end + 1
            continue
        row1_value = chunk.iloc[0, 0]
        chunk = chunk.iloc[1:]
        chunk.columns = chunk.iloc[0]
        chunk.columns = (
            chunk.columns.str.strip()
                         .str.replace(r'\s+', ' ', regex=True)
                         .str.replace("Plnd Orders", "Plnd Ordrs", case=False, regex=False)
        )
        chunk = chunk.iloc[1:]
        chunk = chunk.rename(columns={'Buyer': 'Planner code'})
        chunk['Plant#'] = str(row1_value)[-4:]
        if 'Comments' in chunk.columns:
            chunk['LL part #'] = chunk['Comments'].apply(clean_part_number)
        else:
            chunk['LL part #'] = None
        if 'Planner code' in chunk.columns:
            chunk['Planner code'] = chunk['Planner code'].astype(str).str.strip().str.upper()
        else:
            chunk['Planner code'] = None
        all_data.append(chunk)
        start = end + 1

    if start < len(chunks):
        chunk = chunks.iloc[start:]
        if chunk.shape[0] > 2:
            row1_value = chunk.iloc[0, 0]
            chunk = chunk.iloc[1:]
            chunk.columns = chunk.iloc[0]
            chunk.columns = (
                chunk.columns.str.strip()
                             .str.replace(r'\s+', ' ', regex=True)
                             .str.replace("Plnd Orders", "Plnd Ordrs", case=False, regex=False)
            )
            chunk = chunk.iloc[1:]
            chunk = chunk.rename(columns={'Buyer': 'Planner code'})
            chunk['Plant#'] = str(row1_value)[-4:]
            if 'Comments' in chunk.columns:
                chunk['LL part #'] = chunk['Comments'].apply(clean_part_number)
            else:
                chunk['LL part #'] = None
            if 'Planner code' in chunk.columns:
                chunk['Planner code'] = chunk['Planner code'].astype(str).str.strip().str.upper()
            else:
                chunk['Planner code'] = None
            all_data.append(chunk)

    combined_df = pd.concat(all_data, ignore_index=True)

    # Get unique (Planner code, Plant#) pairs for Database lookup
    planner_pairs = combined_df[['Planner code', 'Plant#']].dropna().drop_duplicates().values.tolist()
    logged_user = 'USER_ID'  # This should be dynamically passed in your app
    planner_dict = get_planners(planner_pairs, logged_user)
    if not planner_dict:
        print("⚠ Planner mapping could not be retrieved due to Database error.")

    # Apply mapping
    combined_df['Planner name'] = combined_df['Planner code'].map(planner_dict).fillna('')

    columns_to_keep = [
        "Plnd Ordrs", "Material", "UL Scheduled", "Planner code", "Planner name", "Date Pkd",
        "Comments", "Last Date in Stock", "Root Cause and corrective action from the planner",
        "Plant#", "LL part #"
    ]
    combined_df = combined_df[[col for col in columns_to_keep if col in combined_df.columns]]
    return combined_df

def clean_part_number(part):
    if pd.isna(part):
        return part

    original = str(part).strip().upper()

    if "NO PKG" in original:
        return "NO PKG ON BOM"

    # Remove standalone "NO L/L" or "NO LL"
    original = re.sub(r'\bNO\s*(L/L|LL)\b\s*', '', original).strip()
    original = re.sub(r'^\s*NO\s+', '', original)

    tokens = [t.strip() for t in re.split(r"[,\s]+", original) if t.strip()]
    clean_parts = []
    seen = set()

    last_prefix, last_plant = "", None

    for token in tokens:
        # Case 1: Match codes with optional prefix: e.g., ZP661-28616 or 661-28616
        m = re.match(r'(?:(?P<prefix>[A-Z]{2}))?(?P<plant>\d{3})-(?P<num>\d+)', token)
        if m:
            # If explicit prefix provided, update last_prefix
            if m.group("prefix"):
                last_prefix = m.group("prefix")
            last_plant = m.group("plant")
            # Use the explicit prefix if present, otherwise just plant code
            full = f"{(m.group('prefix') or '')}{last_plant}-{m.group('num')}"
        elif token.isdigit() and last_plant:
            # Case 2: Bare number (e.g., 32298) → inherit last prefix+plant
            full = f"{last_prefix}{last_plant}-{token}"
        else:
            # Case 3: Anything else (including already valid codes like 602-08701) → keep as-is
            full = token

        if full not in seen:
            seen.add(full)
            clean_parts.append(full)

    return ", ".join(clean_parts) if clean_parts else None

def get_planners(planner_pairs, logged_user):
    """
    Get planner names from Database based on (planner_code, plant_id) pairs using temporary table approach.
    """

    # Prepare values for Database insert
    codes_string = ", ".join([f"('{code}', '{plant}')" for code, plant in planner_pairs])

    # Create temporary table query (in SCHEMA_NAME schema where you have access)
    temp_table_query = f'''
    CREATE OR REPLACE TEMPORARY TABLE DATABASE_NAME.SCHEMA_NAME.TEMP_TABLE (
        PLANNER_CODE VARCHAR,
        PLANT_ID VARCHAR
    )
    '''

    # Insert data query
    insert_to_temp_table_query = f'''
    INSERT INTO DATABASE_NAME.SCHEMA_NAME.TEMP_TABLE (PLANNER_CODE, PLANT_ID) VALUES {codes_string}
    '''

    map_out_query = f'''
    SELECT a.PLANNER_CODE, b.MRP_CONTROLLER_NAME
    FROM DATABASE_NAME.SCHEMA_NAME.TEMP_TABLE AS a
    LEFT JOIN DATABASE_NAME.SCHEMA_NAME.PLANNER_TABLE AS b
    ON b.MRP_CONTROLLER_CD = a.PLANNER_CODE
    AND a.PLANT_ID = b.PLANT_ID
    '''

    # Create query dictionary
    queries_to_send = {
        'creating_table': temp_table_query,
        'inserting_data': insert_to_temp_table_query,
        'mapping': map_out_query
    }

    # Execute using read_data
    results = read_data(queries_to_send, logged_user)
    if isinstance(results, dict) and "error" in results:
        print(results["error"])
        return {}
    map_results = results['mapping']

    # Create mapping dictionary
    code_map_dict = dict(zip(map_results['PLANNER_CODE'], map_results['MRP_CONTROLLER_NAME']))

    return code_map_dict

@app.callback(
    Output("output-table", "children"),
    Output("download-report", "data"),
    Output("download-pdf", "data"),
    Input("generate-report", "n_clicks"),
    State("upload-report", "contents"),
    State("filename-input", "value"),
    prevent_initial_call=True
)
def process_and_display(n_clicks, report_content, filename_input):
    if not report_content:
        return "Report file is required.", None, None

    def parse(contents):
        content_type, content_string = contents.split(',')
        decoded = base64.b64decode(content_string)
        return io.BytesIO(decoded)

    report_bytes = parse(report_content)

    df = read_excel_with_chunks(report_bytes)

    # Display preview table
    preview_table = dash_table.DataTable(
        columns=[{"name": i, "id": i} for i in df.columns],
        data=df.head(10).to_dict("records"),
        style_table={'overflowX': 'auto'},
        style_cell={'textAlign': 'left'}
    )

    filename_base = filename_input.strip() if filename_input else "cleaned_report"
    excel_filename = f"{filename_base}.xlsx"

    # Save Excel output
    output_path = os.path.join(tempfile.gettempdir(), f"{filename_base}.xlsx")
    bold_font = Font(bold=True)
    template_path = "templates/detail.xlsx"
    workbook = load_workbook(template_path)
    sheet = workbook["detail"] if "detail" in workbook.sheetnames else workbook.active

    for row in sheet.iter_rows(min_row=2, max_row=sheet.max_row, max_col=len(df.columns)):
        for cell in row:
            cell.value = None

    export_columns = [
        'Plant#', 'Plnd Ordrs', 'Material', 'LL part #', 'UL Scheduled',
        'Planner code', 'Planner name', 'Date Pkd', 'Comments',
        'Root Cause and corrective action from the planner', 'Last Date in Stock'
    ]
    df = df.reindex(columns=export_columns)

    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=False), start=2):
        for c_idx, value in enumerate(row, start=1):
            sheet.cell(row=r_idx, column=c_idx, value=value)

    # Add summary sheet
    summary_df = (
        df.groupby(['Planner code', 'Planner name', 'Plant#', 'Material', 'LL part #'], dropna=False)
          .agg({
              'UL Scheduled': 'sum',
              'Root Cause and corrective action from the planner': lambda x: ', '.join(x.dropna().unique())
          })
          .rename(columns={'UL Scheduled': 'Total'})
          .reset_index()
    )

    if "summary" in workbook.sheetnames:
        del workbook["summary"]
    summary_sheet = workbook.create_sheet("summary")

    summary_export_columns = [
        'Planner code', 'Planner name', 'Plant#', 'Material', 'LL part #',
        'Total', 'Root Cause and corrective action from the planner'
    ]
    summary_df = summary_df[summary_export_columns]

    # Show Planner code / name / Plant# only once per group (blank duplicates)
    display_df = summary_df.copy()
    dup_mask = display_df.duplicated(subset=['Planner code', 'Planner name', 'Plant#'], keep='first')
    display_df.loc[dup_mask, ['Planner code', 'Planner name', 'Plant#']] = ''

    for r_idx, row in enumerate(dataframe_to_rows(display_df, index=False, header=True), start=1):
        for c_idx, value in enumerate(row, start=1):
            summary_sheet.cell(row=r_idx, column=c_idx, value=value)

    for r in range(2, summary_sheet.max_row + 1):
        summary_sheet.cell(row=r, column=2).font = bold_font
        summary_sheet.cell(row=r, column=4).font = bold_font
        if "Total" in str(summary_sheet.cell(row=r, column=1).value):
            summary_sheet.cell(row=r, column=6).font = bold_font

    # Style header
    header_fill = PatternFill(start_color="D9D9D9", end_color="D9D9D9", fill_type="solid")
    center_align = Alignment(horizontal="center")
    for cell in summary_sheet[1]:
        cell.fill = header_fill
        cell.font = bold_font
        cell.alignment = center_align

    # Insert total rows by Planner code
    grouped = summary_df.groupby('Planner code')
    offset = 1  # Because header is already written
    insertions = []
    for key, group in grouped:
        total = group['Total'].sum()
        last_row = offset + len(group)
        label = f"{key} Total"
        insertions.append((last_row + 1, label, total))
        offset += len(group) + 1

    orange_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
    for row_num, label, total in insertions:
        summary_sheet.insert_rows(row_num)
        summary_sheet.cell(row=row_num, column=1, value=label).font = bold_font
        summary_sheet.cell(row=row_num, column=1).fill = orange_fill
        summary_sheet.cell(row=row_num, column=6, value=total).font = bold_font
        summary_sheet.cell(row=row_num, column=6).fill = orange_fill
        summary_sheet.merge_cells(start_row=row_num, start_column=1, end_row=row_num, end_column=5)

    # Add grand total
    grand_total = summary_df['Total'].sum()
    last_row = summary_sheet.max_row + 2
    summary_sheet.cell(row=last_row, column=1, value="Grand Total").font = bold_font
    summary_sheet.cell(row=last_row, column=1).fill = orange_fill
    summary_sheet.cell(row=last_row, column=6, value=grand_total).font = bold_font
    summary_sheet.cell(row=last_row, column=6).fill = orange_fill
    summary_sheet.merge_cells(start_row=last_row, start_column=1, end_row=last_row, end_column=5)

    workbook.save(output_path)

    return preview_table, dcc.send_file(output_path), None



# def test_clean_part_number():
#     """
#     Run tests to validate that clean_part_number applies prefixes to all numbers and handles 'NO LL' correctly.
#     """
#     # Test 1: VC prefix
#     test_input1 = "VC 123-45678 87654321"
#     expected_output1 = "VC123-45678, VC876-54321"
#     actual_output1 = clean_part_number(test_input1)
#     print(f"Test 1 input: {test_input1}")
#     print(f"Test 1 output: {actual_output1}")
#     assert actual_output1 == expected_output1, f"Test 1 failed: got {actual_output1}"
#     print("✅ clean_part_number VC prefix test passed")

#     # Test 2: NO LL text with multiple numbers
#     test_input2 = "NO LL ZP 111-22222 33344455"
#     expected_output2 = "ZP111-22222, ZP333-44455"
#     actual_output2 = clean_part_number(test_input2)
#     print(f"Test 2 input: {test_input2}")
#     print(f"Test 2 output: {actual_output2}")
#     assert actual_output2 == expected_output2, f"Test 2 failed: got {actual_output2}"
#     print("✅ clean_part_number NO LL test passed")

#     # Test 3: Both prefix and NO LL present
#     test_input3 = "NO LL VC 222-33333 44455566"
#     expected_output3 = "VC222-33333, VC444-55566"
#     actual_output3 = clean_part_number(test_input3)
#     print(f"Test 3 input: {test_input3}")
#     print(f"Test 3 output: {actual_output3}")
#     assert actual_output3 == expected_output3, f"Test 3 failed: got {actual_output3}"
#     print("✅ clean_part_number NO LL with prefix test passed")

# test_clean_part_number()

if __name__ == "__main__":
    app.run(debug=True)