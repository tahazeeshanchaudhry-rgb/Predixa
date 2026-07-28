import sqlite3
conn = sqlite3.connect('sbr.db')
conn.execute("UPDATE users SET plan='pro' WHERE username='tahach1'")
conn.commit()
conn.close()
print('Done — upgraded to pro')