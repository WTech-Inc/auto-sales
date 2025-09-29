import sqlite3

conn = sqlite3.connect('./netcafe.db')

conn.execute('delete from users')

conn.close()