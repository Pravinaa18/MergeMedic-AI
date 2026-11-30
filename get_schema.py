import sqlite3
import os

base = r'C:\Users\maluv\Documents\demo resume\hackathon-mergemedic Ai\MergeMedic-AI'

# Connect to original db and get schema
conn = sqlite3.connect(os.path.join(base, 'mergemedic.db'))
cursor = conn.cursor()

# Get all table names
cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cursor.fetchall()
print('Tables:', tables)

# Get schema for each table
for table in tables:
    tname = table[0]
    cursor.execute(f"SELECT sql FROM sqlite_master WHERE name='{tname}'")
    schema = cursor.fetchone()
    print(f"\nTable {tname}:")
    print(schema[0] if schema else 'No schema found')

# Get all indexes
cursor.execute("SELECT name, sql FROM sqlite_master WHERE type='index'")
indexes = cursor.fetchall()
print("\nIndexes:")
for idx in indexes:
    print(idx)

conn.close()