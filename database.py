import sqlite3

# Connect to database
conn = sqlite3.connect("yemekler.db")
cursor = conn.cursor()

# Create table
cursor.execute("""
CREATE TABLE IF NOT EXISTS yemekler (
    yemek_adi TEXT,
    fiyat INTEGER
)
""")

# Clear existing data for idempotent re-runs
cursor.execute("DELETE FROM yemekler")

# Insert food items
foods = [
    ("Mercimek_Corbasi", 60),
    ("Tarhana_Corbasi", 65),
    ("Sehriye_Corbasi", 55),
    ("Bulgur_Pilavi", 70),
    ("Makarna", 75),
    ("Et_Sote", 200),
    ("Patlican_Kebabi", 170),
    ("Biber_Dolmasi", 130),
    ("Salata", 45),
    ("Sutlac", 80),
]

cursor.executemany("INSERT INTO yemekler VALUES (?, ?)", foods)

conn.commit()
conn.close()

print("Veritabanı başarıyla oluşturuldu!")
