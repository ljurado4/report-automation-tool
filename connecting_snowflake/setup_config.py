import os
import json

def main():
    print("Database Config Setup")

    db_user_email = input("Enter your DB_USER_EMAIL (your database username): ").strip()
    user_auth_info = input("Enter your USER_AUTH_INFO (your authentication information): ").strip()
    db_account = input("Enter your DB_ACCOUNT (your database account): ").strip() #New Input
    db_role = input("Enter your DB_ROLE (your database role): ").strip() #New Input
    db_warehouse = input("Enter your DB_WAREHOUSE (your database warehouse): ").strip() #New Input
    db_database = input("Enter your DB_DATABASE (your database name): ").strip() #New Input
    db_schema = input("Enter your DB_SCHEMA (your database schema): ").strip() #New Input
    db_query_tag = input("Enter your DB_QUERY_TAG (your database query tag): ").strip() #New Input
    auth_token = input("Enter your AUTH_TOKEN: ").strip()

    env_content = f"""DB_USER_EMAIL={db_user_email}
USER_AUTH_INFO={user_auth_info}
DB_ACCOUNT={db_account}
DB_ROLE={db_role}
DB_WAREHOUSE={db_warehouse}
DB_DATABASE={db_database}
DB_SCHEMA={db_schema}
DB_QUERY_TAG={db_query_tag}
AUTH_TOKEN={auth_token}
"""

    output_path = ".env"
    with open(output_path, "w") as f:
        f.write(env_content)

    print(f"\n✅ .env file successfully created at {os.path.abspath(output_path)}")

if __name__ == "__main__":
    main()
