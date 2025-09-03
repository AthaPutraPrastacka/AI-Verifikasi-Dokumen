from modules.database_handler import create_tables

if __name__ == '__main__':
    print("Mempersiapkan database untuk penggunaan pertama kali...")
    create_tables()
    print("Setup database selesai.")