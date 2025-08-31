import sqlite3

conn = sqlite3.connect('netcafe.db')

conn.execute('select * from Users')

conn.close()