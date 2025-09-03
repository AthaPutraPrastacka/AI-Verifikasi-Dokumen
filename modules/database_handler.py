# modules/database_handler.py

from pymongo import MongoClient
from datetime import datetime, timedelta
import hashlib
import pickle
import json

# --- Pengaturan Koneksi ---
MONGO_URI = "mongodb://localhost:27017/"
DB_NAME = "ai_document_verifier_db"

# Buat koneksi global untuk efisiensi
try:
    client = MongoClient(MONGO_URI)
    db = client[DB_NAME]
    
    # Setup indexes untuk performance
    db.users.create_index([("username", 1)], unique=True)
    db.verification_runs.create_index([("pdf_filename", 1), ("doc_type", 1)])
    db.verification_runs.create_index([("verification_timestamp", -1)])
    db.verification_details.create_index([("run_id", 1)])
    db.cache_results.create_index([("file_hash", 1), ("doc_type", 1)], unique=True)
    db.cache_results.create_index([("created_at", 1)], expireAfterSeconds=7*24*3600)  # 7 days TTL
    
    print("Koneksi ke MongoDB berhasil dibuat dengan indexes.")
except Exception as e:
    print(f"FATAL ERROR: Gagal terhubung ke MongoDB. Error: {e}")
    db = None

def hash_password(password):
    """Meng-hash password menggunakan SHA-256 untuk keamanan."""
    return hashlib.sha256(password.encode()).hexdigest()

def add_user(username, password, role='user'):
    """Menambahkan pengguna baru ke koleksi 'users'."""
    if db is None:
        print("Database tidak terkoneksi.")
        return None
    
    try:
        # Cek apakah username sudah ada
        if db.users.find_one({"username": username}):
            print(f"Error: Username '{username}' sudah ada.")
            return None
        
        hashed_password = hash_password(password)
        user_data = {
            "username": username,
            "password_hash": hashed_password,
            "role": role,
            "created_at": datetime.now()
        }
        
        result = db.users.insert_one(user_data)
        print(f"User '{username}' berhasil ditambahkan dengan ID: {result.inserted_id}")
        return result.inserted_id
    except Exception as e:
        print(f"Error saat menambahkan user: {e}")
        return None

def verify_user(username, password):
    """Memverifikasi username dan password dari koleksi 'users'."""
    if db is None: 
        return False
    
    try:
        user_data = db.users.find_one({"username": username})
        if user_data:
            hashed_password_to_check = hash_password(password)
            return user_data["password_hash"] == hashed_password_to_check
        return False
    except Exception as e:
        print(f"Error saat verifikasi user: {e}")
        return False

def save_verification_run(filename, score, level, username, doc_type="BAUT"):
    """Menyimpan data sesi verifikasi dan mengembalikan ID-nya."""
    if db is None: 
        return None
    
    try:
        run_data = {
            "pdf_filename": filename,
            "doc_type": doc_type,
            "verification_timestamp": datetime.now(),
            "overall_score": score,
            "integrity_level": level,
            "verified_by_user": username,
            "processing_version": "optimized_v2"
        }
        
        result = db.verification_runs.insert_one(run_data)
        print(f"Sesi verifikasi berhasil disimpan dengan ID: {result.inserted_id}")
        return result.inserted_id
    except Exception as e:
        print(f"Error saat menyimpan run: {e}")
        return None

def save_verification_details(run_id, results_list):
    """Menyimpan semua item detail verifikasi yang terhubung dengan satu sesi run."""
    if db is None: 
        return
    
    try:
        details_to_save = []
        for item in results_list:
            detail = {
                "run_id": run_id,
                "kategori": item['kategori'],
                "item_name": item['name'],
                "status": item['status'],
                "keterangan": item['keterangan'],
                "halaman": item.get('halaman', []),
                "created_at": datetime.now()
            }
            details_to_save.append(detail)
        
        if details_to_save:
            db.verification_details.insert_many(details_to_save)
            print(f"{len(details_to_save)} detail verifikasi berhasil disimpan ke MongoDB.")
    except Exception as e:
        print(f"Error saat menyimpan detail: {e}")

def check_cache(file_hash, doc_type):
    """Check cached results untuk file yang sama"""
    if db is None:
        return None
    
    try:
        # Cari cache yang belum expired (7 hari)
        cache_entry = db.cache_results.find_one({
            "file_hash": file_hash,
            "doc_type": doc_type,
            "created_at": {"$gte": datetime.now() - timedelta(days=7)}
        })
        
        if cache_entry:
            # Deserialize results
            results_data = pickle.loads(cache_entry["results_data"])
            print(f"Cache hit untuk file hash: {file_hash[:8]}...")
            return results_data
        
        return None
    except Exception as e:
        print(f"Error checking cache: {e}")
        return None

def save_to_cache(file_hash, doc_type, results_data):
    """Simpan hasil ke cache"""
    if db is None:
        return
    
    try:
        # Serialize results
        serialized_data = pickle.dumps(results_data)
        
        cache_entry = {
            "file_hash": file_hash,
            "doc_type": doc_type,
            "results_data": serialized_data,
            "created_at": datetime.now()
        }
        
        # Upsert (update or insert)
        db.cache_results.replace_one(
            {"file_hash": file_hash, "doc_type": doc_type},
            cache_entry,
            upsert=True
        )
        print(f"Results cached untuk file hash: {file_hash[:8]}...")
    except Exception as e:
        print(f"Error saving to cache: {e}")

def get_verification_stats(username=None, days=30):
    """Get statistik verifikasi untuk dashboard"""
    if db is None:
        return {}
    
    try:
        match_filter = {
            "verification_timestamp": {"$gte": datetime.now() - timedelta(days=days)}
        }
        
        if username:
            match_filter["verified_by_user"] = username
        
        # Aggregate statistics
        pipeline = [
            {"$match": match_filter},
            {
                "$group": {
                    "_id": None,
                    "total_documents": {"$sum": 1},
                    "avg_score": {"$avg": "$overall_score"},
                    "score_distribution": {
                        "$push": {
                            "score": "$overall_score",
                            "level": "$integrity_level",
                            "date": "$verification_timestamp"
                        }
                    }
                }
            }
        ]
        
        result = list(db.verification_runs.aggregate(pipeline))
        
        if result:
            return result[0]
        else:
            return {"total_documents": 0, "avg_score": 0, "score_distribution": []}
            
    except Exception as e:
        print(f"Error getting stats: {e}")
        return {}

def get_common_failures(doc_type="BAUT", limit=10):
    """Get item yang paling sering gagal untuk improvement"""
    if db is None:
        return []
    
    try:
        pipeline = [
            {
                "$lookup": {
                    "from": "verification_runs",
                    "localField": "run_id",
                    "foreignField": "_id",
                    "as": "run_info"
                }
            },
            {"$unwind": "$run_info"},
            {"$match": {
                "run_info.doc_type": doc_type,
                "status": {"$in": ["TIDAK OK", "REVIEW"]}
            }},
            {
                "$group": {
                    "_id": "$item_name",
                    "failure_count": {"$sum": 1},
                    "kategori": {"$first": "$kategori"}
                }
            },
            {"$sort": {"failure_count": -1}},
            {"$limit": limit}
        ]
        
        return list(db.verification_details.aggregate(pipeline))
    except Exception as e:
        print(f"Error getting failure stats: {e}")
        return []

def cleanup_old_cache(days=30):
    """Cleanup cache entries yang sudah terlalu lama"""
    if db is None:
        return
    
    try:
        cutoff_date = datetime.now() - timedelta(days=days)
        result = db.cache_results.delete_many({
            "created_at": {"$lt": cutoff_date}
        })
        print(f"Cleaned up {result.deleted_count} old cache entries")
    except Exception as e:
        print(f"Error cleaning cache: {e}")

def create_tables():
    """Initialize database collections dan indexes"""
    if db is None:
        print("Database tidak terkoneksi, tidak dapat membuat tabel.")
        return
    
    try:
        # Buat collections jika belum ada
        collections = ['users', 'verification_runs', 'verification_details', 'cache_results']
        existing_collections = db.list_collection_names()
        
        for collection in collections:
            if collection not in existing_collections:
                db.create_collection(collection)
                print(f"Collection '{collection}' berhasil dibuat.")
        
        # Setup additional indexes
        db.users.create_index([("username", 1)], unique=True)
        db.verification_runs.create_index([("pdf_filename", 1), ("doc_type", 1)])
        db.verification_runs.create_index([("verification_timestamp", -1)])
        db.verification_runs.create_index([("verified_by_user", 1)])
        db.verification_details.create_index([("run_id", 1)])
        db.verification_details.create_index([("status", 1)])
        db.cache_results.create_index([("file_hash", 1), ("doc_type", 1)], unique=True)
        db.cache_results.create_index([("created_at", 1)], expireAfterSeconds=7*24*3600)
        
        print("Database setup selesai dengan indexes optimal.")
        
    except Exception as e:
        print(f"Error creating tables: {e}")
