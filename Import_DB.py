import pandas as pd
import sqlite3

# Path for excel file
excel_file_path = '/Users/pavanadapala/Inventory/Import.xlsx'

# Read the excel file
df = pd.read_excel(excel_file_path, sheet_name='Data')

# Connect to Database
conn = sqlite3.connect('/Users/pavanadapala/Inventory/Database/Inv_DB.db')

# Create cursor object
cursor = conn.cursor()

# Define table name
table_name = 'Inventory_data'

# Ensure the table exists
cursor.execute(f'''
    CREATE TABLE IF NOT EXISTS {table_name} (
        Brand TEXT,
        Qty INTEGER,
        Description TEXT PRIMARY KEY,
        Price INTEGER
        Cost_Price INTEGER
        Selling_Price INTEGER
    )
''')

# Iterate over the dataframe rows
for index, row in df.iterrows():
    # Extract data from dataframe
    Description = row['DESCRIPTION']
    Brand = row['BRAND']
    Qty = row['QTY SHIPPED']
    Price = row['UNIT PRICE']
    cost_price = row ['COST PRICE']
    selling_price = row['SELLING PRICE']
    #Invoice = row['INVOICE']
    
    # Check if the entry with the same Description exists
    cursor.execute(f'SELECT Description from {table_name} WHERE Description = ?', (Description,))
    result = cursor.fetchone()
    
    if result:
        # If entry exists, update Qty
        cursor.execute(f'SELECT Qty from {table_name} WHERE Description = ?', (Description,))
        existing_qty = cursor.fetchone()[0]
        new_qty = existing_qty + Qty  # Add the new quantity to the existing quantity
        cursor.execute(f'UPDATE {table_name} SET Qty = ? WHERE Description = ?', (new_qty, Description))
        print(f"Updated Qty for Description '{Description}' : new Qty = {new_qty}")
    else:
        # If no entry exists, insert the row
        cursor.execute(f'''INSERT INTO {table_name} (Description, Brand, Qty, Price, Cost_price, Selling_price) VALUES (?,?,?,?,?,?)''', (Description, Brand, Qty, Price, cost_price, selling_price))
        print(f"Inserted new entry for Description '{Description}' with Qty = {Qty} and Price = {Price}")

# Commit changes
conn.commit()

# Close cursor and connection
cursor.close()
conn.close()

print("Data from excel updated to Database")

    
        
        