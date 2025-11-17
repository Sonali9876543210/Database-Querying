import pandas as pd
import sqlite3

# --- 1. BULK INSERT: Load CSVs and Create Database ---
print("--- Step 1: Loading CSVs and Bulk Inserting Data (Fixed Encoding and Engine) ---")
try:
    # List of files and their desired table names
    files = {
        'fact_table.csv': 'fact_table',
        'item_dim.csv': 'item_dim',
        'store_dim.csv': 'store_dim',
        'time_dim.csv': 'time_dim',
        'customer_dim.csv': 'customer_dim',
        'Trans_dim.csv': 'trans_dim'
    }

    # Create an in-memory SQLite connection (fast and temporary)
    conn = sqlite3.connect(':memory:')

    # Load and bulk insert each file
    for filename, table_name in files.items():
        # *** FINAL FIX APPLIED HERE ***
        # 1. engine='python' (Fixed previous C-engine error)
        # 2. encoding='latin-1' (Fixed UnicodeDecodeError)
        df = pd.read_csv(filename, engine='python', encoding='latin-1')
        
        # Use if_exists='replace' for table creation and bulk insert
        df.to_sql(table_name, conn, index=False, if_exists='replace')
        print(f"Successfully loaded {filename} into table '{table_name}'.")

except FileNotFoundError as e:
    print(f"\nERROR: Could not find file {e.filename}. Ensure all 6 CSVs are in the script directory.")
    exit()
except UnicodeDecodeError:
    # If latin-1 fails, try windows-1252 as an immediate alternative
    print("\n--- WARNING: latin-1 failed. Attempting with encoding='windows-1252' ---")
    try:
        conn = sqlite3.connect(':memory:') # Re-initialize connection
        for filename, table_name in files.items():
            df = pd.read_csv(filename, engine='python', encoding='windows-1252')
            df.to_sql(table_name, conn, index=False, if_exists='replace')
            print(f"Successfully re-loaded {filename} into table '{table_name}' with windows-1252.")
    except Exception as e:
        print(f"\nFATAL ERROR: Failed to load data even with windows-1252. Original error: {e}")
        exit()


# --- 2. EXECUTE ANALYSIS QUERIES ---
print("\n--- Step 2: Executing Analysis Queries ---")

# --- Query 5 Setup: Simulate View Creation ---
# (Using the same logic as before)
query_view_definition = """
SELECT
    td.date,
    sd.division,
    SUM(ft.total_price) AS daily_revenue
FROM
    fact_table ft
INNER JOIN
    time_dim td ON ft.time_key = td.time_key
INNER JOIN
    store_dim sd ON ft.store_key = sd.store_key
GROUP BY
    td.date, sd.division
"""
# Create a temporary view in the in-memory database
conn.execute(f"CREATE TEMP VIEW Daily_Sales_V AS {query_view_definition}")


# List of analysis queries to run (The SQL itself remains unchanged)
analysis_queries = {
    "Query 1: Sales by Product Category": """
        SELECT id.desc AS category, SUM(ft.quantity) AS total_quantity_sold, SUM(ft.total_price) AS total_revenue
        FROM fact_table ft INNER JOIN item_dim id ON ft.item_key = id.item_key
        GROUP BY id.desc ORDER BY total_revenue DESC;
    """,
    "Query 2: Top 5 Highest Total Price Transactions": """
        SELECT payment_key, coustomer_key, time_key, total_price
        FROM fact_table ORDER BY total_price DESC LIMIT 5;
    """,
    "Query 3: Total Sales by Division and Year": """
        SELECT sd.division, td.year, SUM(ft.total_price) AS total_revenue
        FROM fact_table ft
        INNER JOIN store_dim sd ON ft.store_key = sd.store_key
        INNER JOIN time_dim td ON ft.time_key = td.time_key
        GROUP BY sd.division, td.year ORDER BY sd.division, td.year;
    """,
    "Query 4: Customers who paid with Cash (Subquery)": """
        SELECT cd.coustomer_key, cd.name
        FROM customer_dim cd
        WHERE cd.coustomer_key IN (
            SELECT DISTINCT ft.coustomer_key
            FROM fact_table ft
            INNER JOIN trans_dim td ON ft.payment_key = td.payment_key
            WHERE td.trans_type = 'cash'
        ) LIMIT 10;
    """,
    "Query 5: Average Daily Revenue per Division (Querying View)": """
        SELECT division, AVG(daily_revenue) AS average_daily_revenue
        FROM Daily_Sales_V
        GROUP BY division ORDER BY average_daily_revenue DESC;
    """
}

# Run all queries and print results
for name, sql in analysis_queries.items():
    result = pd.read_sql_query(sql, conn)
    print(f"\n--- {name} ---")
    if name == "Query 5: Average Daily Revenue per Division (Querying View)":
        result['average_daily_revenue'] = result['average_daily_revenue'].round(2)
    print(result.to_markdown(index=False, numalign="left", stralign="left"))


# Close the database connection
conn.close()