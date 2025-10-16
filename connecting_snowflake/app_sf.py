# import pandas as pd
import os
import json
from datetime import datetime
import snowflake.connector
#from snowauth.idms_oauth_api import IDMSAPI # Remove this line as snowauth is internal

try:
    print('Gathering Needed Variables')
    # using external env
    # NEVER commit these to a public repository!  Use secure secrets management.
    DB_USER_ID = os.getenv("DB_USER_ID")  # batch user id
    DB_PASSWORD = os.getenv("DB_PASSWORD")  # batch user pw
    DB_ACCOUNT = os.getenv("DB_ACCOUNT") #SF env
    DB_ROLE = os.getenv("DB_ROLE") #SF role
    DB_WAREHOUSE = os.getenv("DB_WAREHOUSE") #SF warehouse
    DB_DATABASE = os.getenv("DB_DATABASE") #SF database
    DB_SCHEMA = os.getenv("DB_SCHEMA") #SF schema
    DB_QUERY_TAG = os.getenv("DB_QUERY_TAG")#Query tag
    var = [DB_USER_ID, DB_PASSWORD, DB_ACCOUNT,DB_ROLE,DB_WAREHOUSE,DB_DATABASE,DB_SCHEMA]
    if any(value is None for value in var):
        raise ValueError("Not all environment variables are set")
    var = 'ext'
    print("        |__ Variables have been set from env")
except Exception as external_env:
    print(f'    |__ Could not find required info in external env due to error-> {external_env}\n    |__ searching in local info..')
    try:
        # Load database credentials and query from config file
        CONFIG_FILE = os.path.join(os.path.dirname(__file__), "snowflake_config.json")
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
            DB_USER_EMAIL = config["DB_USER_EMAIL"] #Apple email
            DB_ACCOUNT = config["DB_ACCOUNT"] #SF env
            USER_AUTH_INFO = config["USER_AUTH_INFO"] # Apple connect - Generic Name
            DB_ROLE = config["DB_ROLE"] #SF role
            DB_WAREHOUSE = config["DB_WAREHOUSE"] #SF warehouse
            DB_DATABASE = config["DB_DATABASE"] #SF database
            DB_SCHEMA = config["DB_SCHEMA"] #SF schema
            DB_QUERY_TAG = config["DB_QUERY_TAG"]  # Query tag
            var = [DB_USER_EMAIL,DB_ACCOUNT,USER_AUTH_INFO, DB_ROLE,DB_WAREHOUSE,DB_DATABASE,DB_SCHEMA, DB_QUERY_TAG]
            if any(value is None for value in var):
                raise ValueError(f"Not all variables are set in config file")
            var = 'loc'
            print("        |__ Variables have been set from local")
    except Exception as local_env:
        print(f'Could not find required info in local env either due to error-> {local_env}\n')
        exit(1)

# Raise a custom exception
class CustomError(Exception):
    pass


def parse_time(time_taken):
    # Extract total seconds and microseconds
    seconds = time_taken.seconds
    microseconds = time_taken.microseconds
    # Calculate hours, minutes, and seconds
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60
    # Convert microseconds to milliseconds
    milliseconds = microseconds // 1000
    return f"{hours}hours {minutes}minutes {seconds}seconds {milliseconds}ms"


# connect to sf with local env
def get_snowflake_connection_user(user_dsid):
    now = datetime.now()
    query_tag_run_id = now.strftime("%Y%m%d%H%M%S%f")[:-3]
    query_tag = f"""{DB_QUERY_TAG}, DSID:{user_dsid}"""
    query_tag = f"""{query_tag}, RUN_ID:{query_tag_run_id};"""
    connection = snowflake.connector.connect(
        user = DB_USER_EMAIL,
        account = DB_ACCOUNT,
        #authenticator = "oauth", # Generic
        #token = IDMSAPI._IDMSAPI__get_access_token(dict(sf_env='ist-gbi', apple_connect_id = USER_APPLE_CONNECT)), #Generic
        password = "PLACEHOLDER_PASSWORD", # Add as a placeholder
        role = DB_ROLE,
        warehouse = DB_WAREHOUSE,
        database = DB_DATABASE,
        schema = DB_SCHEMA,
        session_parameters = {'QUERY_TAG':query_tag})
    return connection

# connect to sf with external env
def get_snowflake_connection_batch(user_dsid):
    now = datetime.now()
    query_tag_run_id = now.strftime("%Y%m%d%H%M%S%f")[:-3]
    query_tag = f"""{DB_QUERY_TAG}, DSID:{user_dsid}"""
    query_tag = f"""{query_tag}, RUN_ID:{query_tag_run_id};"""
    ctx = snowflake.connector.connect(
        user = DB_USER_ID,
        password = DB_PASSWORD,
        account = DB_ACCOUNT,
        role = DB_ROLE,
        warehouse = DB_WAREHOUSE,
        database = DB_DATABASE,
        schema = DB_SCHEMA,
        session_parameters = {'QUERY_TAG': query_tag})
    return ctx

# read from SnowFlake
def read_data(query, logged_user):
    print(f'In read_data, logged user DSID: {logged_user}')
    con = None
    try:
        print("    |_ Establishing Snowflake connection")
        con = get_snowflake_connection_batch(logged_user) if var == 'ext' else get_snowflake_connection_user(logged_user)
        print('    |_ Connection to Snowflake established')
    except Exception as e:
        print(f'    |_ Error while connecting to Snowflake due to error-> {e}')
        return False

    try:
        cs = con.cursor()
        if isinstance(query,dict):
            results_dict = {}
            # Loop through each key-value pair
            for key, value in query.items():
                # Processing queries
                print(f"    |_ Processing query for {key}")
                query_start_time = datetime.now()
                cs.execute(value)
                query_duration = datetime.now() - query_start_time
                print(f"        |_ Read query finished executing {key} in {parse_time(query_duration)}")

                # Only fetch results for SELECT queries
                if value.strip().lower().startswith("select"):
                    print("        |_ Fetching results into pandas DataFrame")
                    results_dict[key] = cs.fetch_pandas_all()
                else:
                    results_dict[key] = None
            print('    |_ Closing Snowflake connection')
            con.close()
            print('    |_ Sending dictionary with results for next steps')
            return results_dict
        else:
            print(f"    |_ Processing query")
            query_start_time = datetime.now()
            cs.execute(query)
            query_duration = datetime.now() - query_start_time
            print(f"        |_ Read query finished executing in {query_duration}")
            print("        |_ Transforming to pandas dataframes")
            df = cs.fetch_pandas_all()
            print('    |_ Closing Snowflake connection')
            con.close()
            print('    |_ Sending Dataframe for next steps')
            return df
    except Exception as err:
        print(f'    |_ Error while reading from Snowflake due -> {err}')
        raise CustomError(err)

# write to SnowFlake
def write_data(query, logged_user):
    print(f'In write_data, logged user DSID: {logged_user}')
    # write method will only work with user type connection since batch limited to read only
    con = None
    try:
        print("    |_ Establishing Snowflake connection")
        con = get_snowflake_connection_batch(logged_user) if var == 'ext' else get_snowflake_connection_user(logged_user)
        print('    |_ Connection to Snowflake established')
    except Exception as e:
        print(f'    |_ Error while connecting to Snowflake due to error-> {e}')
        return False

    try:
        cs = con.cursor()
        if isinstance(query,dict):
            # Loop through each key-value pair
            for key, value in query.items():
                # Processing queries
                print(f"    |_ Processing query for {key}")
                query_start_time = datetime.now()
                cs.execute(value)
                query_duration = datetime.now() - query_start_time
                print(f"        |_ Write query finished executing {key} in {parse_time(query_duration)}")
        else:
            print(f"    |_ Processing query")
            query_start_time = datetime.now()
            cs.execute(query)
            query_duration = datetime.now() - query_start_time
            print(f"        |_ Write query finished executing in {query_duration}")
        print('    |_ Closing Snowflake connection')
        con.close()
        print('    |_ Returning confirmation')
        return True
    except Exception as err2:
        print(f'    |_ Error while writing to Snowflake due -> {err2}')
        raise CustomError(err2)
