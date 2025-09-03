import os
import cv2
import numpy as np
import gc
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import lru_cache
from Verifikasi_Fuzzy_Fix import VERIFICATION_TEMPLATES
import pytesseract
from modules.dl_classifier import predict_page_class
import tempfile
import fitz
import time
from fuzzywuzzy import fuzz

# Import optional dependencies dengan error handling
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    print("⚠️ sentence-transformers not available. Semantic similarity disabled.")
    SENTENCE_TRANSFORMERS_AVAILABLE = False

try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    print("⚠️ EasyOCR not available. Using Tesseract only.")
    EASYOCR_AVAILABLE = False

try:
    from PIL import Image
    import io
    PIL_AVAILABLE = True
except ImportError:
    print("⚠️ PIL not available")
    PIL_AVAILABLE = False

# Import database handler dengan error handling
try:
    from modules.database_handler import save_verification_run, save_verification_details
    # Check if cache functions exist
    try:
        from modules.database_handler import check_cache, save_to_cache
        CACHE_AVAILABLE = True
    except ImportError:
        CACHE_AVAILABLE = False
    DATABASE_AVAILABLE = True
except ImportError:
    print("⚠️ Database handler not available")
    DATABASE_AVAILABLE = False
    CACHE_AVAILABLE = False

# Global variables untuk caching
semantic_model = None
processed_cache = {}

def get_semantic_model():
    """Load semantic model sekali saja"""
    global semantic_model
    if semantic_model is None and SENTENCE_TRANSFORMERS_AVAILABLE:
        try:
            semantic_model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        except Exception as e:
            print(f"Failed to load semantic model: {e}")
            semantic_model = None
    return semantic_model

def get_file_hash(file_path):
    """Generate hash untuk caching"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_md5.update(chunk)
    return hash_md5.hexdigest()

# ========== OPTIMISASI UTAMA ==========

def preprocess_image_optimized(image):
    """Optimasi image dengan multi-level processing"""
    try:
        # Convert PIL ke OpenCV jika perlu
        if hasattr(image, 'convert'):
            image = cv2.cvtColor(np.array(image.convert('RGB')), cv2.COLOR_RGB2BGR)
        
        # Smart resizing berdasarkan ukuran asli
        height, width = image.shape[:2]
        if width > 2000:
            scale = 1200 / width  # Lebih agresif resize
        elif width > 1500:
            scale = 1000 / width
        else:
            scale = 1.0
            
        if scale < 1.0:
            new_width = int(width * scale)
            new_height = int(height * scale)
            image = cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_AREA)
        
        # Advanced preprocessing
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Adaptive denoising
        try:
            denoised = cv2.fastNlMeansDenoising(gray, h=10, templateWindowSize=7, searchWindowSize=21)
        except Exception:
            denoised = gray
        
        # Multi-threshold approach
        try:
            binary1 = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
            binary2 = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, 3)
            # Combine thresholds
            combined = cv2.bitwise_and(binary1, binary2)
            return combined
        except Exception:
            return denoised
        
    except Exception as e:
        print(f"Preprocessing error: {e}")
        return image

def extract_text_with_multiple_ocr(image):
    """Multi-OCR approach untuk akurasi tinggi"""
    try:
        processed_img = preprocess_image_optimized(image)
        
        # Primary OCR: Tesseract dengan config optimal
        custom_config = r'--oem 3 --psm 6 -l ind+eng'
        text_tesseract = pytesseract.image_to_string(processed_img, config=custom_config)
        
        # Backup OCR: EasyOCR jika tersedia
        if EASYOCR_AVAILABLE:
            try:
                reader = easyocr.Reader(['id', 'en'], gpu=False, verbose=False)
                results = reader.readtext(np.array(processed_img), detail=0)
                text_easyocr = ' '.join(results)
                
                # Combine results dengan voting
                if len(text_easyocr.strip()) > len(text_tesseract.strip()):
                    return text_easyocr.strip()
                else:
                    return text_tesseract.strip()
            except Exception as e:
                print(f"EasyOCR error: {e}")
                return text_tesseract.strip()
        else:
            return text_tesseract.strip()
            
    except Exception as e:
        print(f"OCR Error: {e}")
        return ""

def extract_pdf_chunked(pdf_path, chunk_size=15, max_workers=8):
    """Chunked processing untuk dokumen besar"""
    print(f"🔄 Processing PDF in chunks of {chunk_size} pages...")
    
    try:
        doc = fitz.open(pdf_path)
        total_pages = len(doc)
        print(f"📄 Total pages: {total_pages}")
        
        all_pages_text = []
        all_page_classes = []
        
        # Process dalam chunks
        for chunk_start in range(0, total_pages, chunk_size):
            chunk_end = min(chunk_start + chunk_size, total_pages)
            print(f"Processing pages {chunk_start + 1}-{chunk_end}...")
            
            # Convert chunk ke images dengan DPI optimal
            chunk_images = []
            temp_paths = []
            
            for page_num in range(chunk_start, chunk_end):
                page = doc[page_num]
                # DPI rendah untuk speed, tapi cukup untuk OCR
                pix = page.get_pixmap(dpi=150)
                
                # Save temporary untuk vision classification
                temp_path = os.path.join(tempfile.gettempdir(), f"temp_page_{page_num}.jpg")
                pix.save(temp_path)
                temp_paths.append(temp_path)
                
                # Convert ke PIL untuk OCR jika PIL tersedia
                if PIL_AVAILABLE:
                    img_data = pix.tobytes("ppm")
                    pil_image = Image.open(io.BytesIO(img_data))
                    chunk_images.append(pil_image)
                else:
                    # Fallback: baca dari temp file
                    chunk_images.append(temp_path)
            
            # Parallel OCR processing
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                chunk_texts = list(executor.map(extract_text_with_multiple_ocr, chunk_images))
            
            # Vision classification (sequential untuk avoid memory issues)
            chunk_classes = []
            for temp_path in temp_paths:
                if os.path.exists(temp_path):
                    page_class = predict_page_class(temp_path)
                    chunk_classes.append(page_class)
                    os.remove(temp_path)  # Cleanup immediately
                else:
                    chunk_classes.append("UNKNOWN")
            
            all_pages_text.extend(chunk_texts)
            all_page_classes.extend(chunk_classes)
            
            # Memory cleanup
            del chunk_images
            gc.collect()
            
            print(f"✅ Completed chunk {chunk_start//chunk_size + 1}/{(total_pages-1)//chunk_size + 1}")
        
        doc.close()
        return all_pages_text, all_page_classes
        
    except Exception as e:
        print(f"Error in chunked processing: {e}")
        return [], []

def intelligent_item_matching(item_name, pages_text):
    """Advanced matching dengan fuzzy + semantic similarity"""
    found_pages = []
    item_lower = item_name.lower()
    
    # Extract key terms dengan prioritas
    priority_terms = []
    context_terms = []
    
    # Rule-based term extraction
    if "nota dinas" in item_lower:
        priority_terms = ["nota", "dinas"]
        context_terms = ["pelaksanaan", "uji", "terima"]
    elif "surat permintaan" in item_lower:
        priority_terms = ["surat", "permintaan"]
        context_terms = ["uji", "terima", "mitra"]
    elif "foto material" in item_lower:
        priority_terms = ["foto", "material"]
        context_terms = ["terpasang", "boq", "dokumentasi"]
    elif "form opm" in item_lower:
        priority_terms = ["form", "opm"]
        context_terms = ["optical", "power", "meter"]
    elif "file pdf otdr" in item_lower:
        priority_terms = ["otdr", "file"]
        context_terms = ["pdf", "optical", "reflectometer"]
    elif "boq" in item_lower:
        priority_terms = ["boq", "bill", "quantity"]
        context_terms = ["akhir", "uji", "terima"]
    else:
        # Fallback: split item name
        words = [w.lower() for w in item_name.split() if len(w) > 2]
        priority_terms = words[:2] if len(words) >= 2 else words
        context_terms = words[2:] if len(words) > 2 else []
    
    # Semantic model untuk advanced matching
    semantic_model = get_semantic_model()
    
    for page_num, page_text in enumerate(pages_text, 1):
        page_lower = page_text.lower()
        
        # Multi-level scoring
        scores = []
        
        # 1. Exact match score
        exact_matches = sum(1 for term in priority_terms if term in page_lower)
        exact_score = exact_matches / len(priority_terms) if priority_terms else 0
        scores.append(('exact', exact_score, 0.4))
        
        # 2. Fuzzy match score
        if priority_terms:
            fuzzy_scores = []
            page_lines = page_lower.split('\n')
            for term in priority_terms:
                best_fuzzy = max([fuzz.partial_ratio(term, line) for line in page_lines] + [0])
                fuzzy_scores.append(best_fuzzy / 100.0)
            fuzzy_score = sum(fuzzy_scores) / len(fuzzy_scores)
        else:
            fuzzy_score = 0
        scores.append(('fuzzy', fuzzy_score, 0.3))
        
        # 3. Context score
        context_matches = sum(1 for term in context_terms if term in page_lower)
        context_score = context_matches / len(context_terms) if context_terms else 0
        scores.append(('context', context_score, 0.2))
        
        # 4. Semantic similarity (jika model tersedia)
        if semantic_model and len(page_text.strip()) > 20:
            try:
                page_embedding = semantic_model.encode([page_text[:500]])  # Limit untuk speed
                item_embedding = semantic_model.encode([item_name])
                similarity = np.dot(page_embedding[0], item_embedding[0]) / (
                    np.linalg.norm(page_embedding) * np.linalg.norm(item_embedding)
                )
                scores.append(('semantic', similarity, 0.1))
            except Exception:
                scores.append(('semantic', 0, 0.1))
        else:
            scores.append(('semantic', 0, 0.1))
        
        # Weighted final score
        final_score = sum(score * weight for _, score, weight in scores)
        
        # Accept dengan threshold yang lebih intelligent
        threshold = 0.25 if any(term in page_lower for term in priority_terms) else 0.35
        
        if final_score >= threshold:
            found_pages.append((page_num, final_score))
    
    # Sort by score dan return page numbers
    found_pages.sort(key=lambda x: x[1], reverse=True)
    return [page_num for page_num, score in found_pages]

def enhanced_content_validation(page_text, item_name):
    """Enhanced content validation dengan rule engine"""
    page_lower = page_text.lower()
    
    # Advanced validation rules
    validation_rules = {
        "Foto Material terpasang sesuai BOQ": {
            "required_any": ["foto", "material", "terpasang", "gambar", "dokumentasi", "evidence"],
            "forbidden": ["belum terpasang", "belum dipasang", "not installed", "tidak terpasang"],
            "min_chars": 50,
            "context_bonus": ["boq", "sesuai", "spec", "spesifikasi"]
        },
        "Form OPM": {
            "required_any": ["form", "opm", "formulir", "measurement", "optical", "power"],
            "context_bonus": ["meter", "pengukuran", "hasil", "data"],
            "min_chars": 30
        },
        "File PDF OTDR": {
            "required_any": ["otdr", "file", "pdf", "optical", "reflectometer"],
            "context_bonus": ["result", "report", "measurement", "test", "trace"],
            "min_chars": 20
        },
        "Nota Dinas Pelaksanaan Uji Terima": {
            "required_any": ["nota", "dinas", "pelaksanaan", "memorandum", "surat"],
            "context_bonus": ["uji", "terima", "pelaksanaan", "penugasan"],
            "min_chars": 100
        },
        "Surat Permintaan Uji Terima dari Mitra": {
            "required_any": ["surat", "permintaan", "permohonan", "mohon"],
            "context_bonus": ["uji", "terima", "mitra", "vendor"],
            "min_chars": 80
        }
    }
    
    rule = validation_rules.get(item_name, {})
    if not rule:
        return True  # No specific rule, accept
    
    # Check required terms
    required_any = rule.get("required_any", [])
    if required_any:
        has_required = any(word in page_lower for word in required_any)
        if not has_required:
            return False
    
    # Check forbidden terms
    forbidden = rule.get("forbidden", [])
    if any(word in page_lower for word in forbidden):
        return False
    
    # Check minimum content length
    min_chars = rule.get("min_chars", 20)
    if len(page_text.strip()) < min_chars:
        return False
    
    return True

def compare_with_template_enhanced(pages_text, page_classes, doc_type):
    """Enhanced template comparison dengan intelligent matching"""
    template = VERIFICATION_TEMPLATES.get(doc_type, [])
    results = []
    
    print(f"🔍 Processing {len(template)} template items...")
    
    for idx, item in enumerate(template):
        item_name = item["name"]
        print(f"  Processing: {item_name}")
        
        # Intelligent page finding
        candidate_pages = intelligent_item_matching(item_name, pages_text)
        
        if candidate_pages:
            # Validate content untuk setiap candidate
            valid_pages = []
            for page_num in candidate_pages:
                if page_num <= len(pages_text):
                    page_text = pages_text[page_num - 1]
                    if enhanced_content_validation(page_text, item_name):
                        valid_pages.append(page_num)
            
            if valid_pages:
                status = "OK"
                pages_info = f"Halaman {', '.join(map(str, valid_pages[:3]))}"  # Limit display
                if len(valid_pages) > 3:
                    pages_info += f" (+{len(valid_pages)-3} lainnya)"
                keterangan = f"DITEMUKAN di {pages_info}"
                final_pages = valid_pages
            else:
                # Found candidates but validation failed
                status = "REVIEW"  # New status untuk manual review
                pages_info = f"Halaman {', '.join(map(str, candidate_pages[:3]))}"
                keterangan = f"PERLU REVIEW di {pages_info}"
                final_pages = candidate_pages
        else:
            status = "TIDAK OK"
            keterangan = "TIDAK DITEMUKAN dalam dokumen"
            final_pages = []
        
        results.append({
            "kategori": item["kategori"],
            "name": item_name,
            "status": status,
            "keterangan": keterangan,
            "halaman": final_pages
        })
    
    return results

def process_verification_optimized(pdf_path, doc_type, username="anonymous"):
    """
    Main optimized verification function
    """
    print(f"🚀 Starting optimized verification for: {os.path.basename(pdf_path)}")
    start_time = time.time()
    
    # Validasi input
    if not os.path.exists(pdf_path):
        return [], 0, "ERROR: File tidak ditemukan"
    
    if doc_type not in VERIFICATION_TEMPLATES:
        return [], 0, "ERROR: Template tidak ditemukan"
    
    try:
        # Check cache terlebih dahulu
        if CACHE_AVAILABLE:
            try:
                file_hash = get_file_hash(pdf_path)
                cached_result = check_cache(file_hash, doc_type)
                if cached_result:
                    print("✅ Using cached result")
                    return cached_result
            except Exception as e:
                print(f"Cache check error: {e}")
        
        # Extract text dengan chunked processing
        print("📄 Extracting text from PDF...")
        pages_text, page_classes = extract_pdf_chunked(pdf_path, chunk_size=15, max_workers=8)
        
        if not pages_text:
            return [], 0, "ERROR: Tidak dapat mengekstrak teks dari PDF"
        
        print(f"🔍 Analyzing {len(pages_text)} pages against template...")
        
        # Enhanced template comparison
        results = compare_with_template_enhanced(pages_text, page_classes, doc_type)
        
        # Calculate score dengan weighted system
        ok_count = sum(1 for item in results if item["status"] == "OK")
        review_count = sum(1 for item in results if item["status"] == "REVIEW")
        total_items = len(results)
        
        # Weighted scoring: OK=100%, REVIEW=50%, NOT_OK=0%
        weighted_score = (ok_count * 100 + review_count * 50) / total_items if total_items > 0 else 0
        
        # Determine level
        if weighted_score >= 95:
            level = "SANGAT BAIK"
        elif weighted_score >= 85:
            level = "BAIK"
        elif weighted_score >= 70:
            level = "CUKUP"
        else:
            level = "PERLU REVIEW"
        
        processing_time = time.time() - start_time
        print(f"✅ Verification complete in {processing_time:.1f}s! Score: {weighted_score:.1f}%")
        
        # Save results
        if DATABASE_AVAILABLE:
            try:
                run_id = save_verification_run(
                    os.path.basename(pdf_path), 
                    weighted_score, 
                    level, 
                    username
                )
                if run_id:
                    save_verification_details(run_id, results)
                    print("💾 Results saved to database")
                    
                    # Save to cache jika tersedia
                    if CACHE_AVAILABLE:
                        try:
                            save_to_cache(file_hash, doc_type, (results, weighted_score, level))
                            print("💾 Results cached")
                        except Exception as e:
                            print(f"Cache save error: {e}")
                            
            except Exception as e:
                print(f"⚠️ Database save error: {e}")
        
        return results, weighted_score, level
        
    except Exception as e:
        print(f"❌ Error in verification process: {e}")
        import traceback
        traceback.print_exc()
        return [], 0, f"ERROR: {str(e)}"

# Backward compatibility
def process_verification(pdf_path, doc_type, username="anonymous"):
    """Wrapper untuk backward compatibility"""
    return process_verification_optimized(pdf_path, doc_type, username)

# Testing function
def test_verification_optimized():
    """Enhanced testing function"""
    test_pdf = "test_document.pdf"
    doc_type = "BAUT"
    
    if os.path.exists(test_pdf):
        print(f"🧪 Testing optimized verification with {test_pdf}")
        start_time = time.time()
        
        results, score, level = process_verification_optimized(test_pdf, doc_type, "test_user")
        
        end_time = time.time()
        print(f"\n📊 Test Results:")
        print(f"Processing Time: {end_time - start_time:.2f} seconds")
        print(f"Score: {score:.1f}%")
        print(f"Level: {level}")
        print(f"Total items: {len(results)}")
        print(f"OK items: {len([r for r in results if r['status'] == 'OK'])}")
        print(f"Review items: {len([r for r in results if r['status'] == 'REVIEW'])}")
        
        # Show first few results
        for i, result in enumerate(results[:5]):
            print(f"{i+1}. {result['name']}: {result['status']}")
    else:
        print(f"❌ Test file not found: {test_pdf}")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        doc_type = sys.argv[2] if len(sys.argv) > 2 else "BAUT"
        
        print(f"🚀 Processing: {pdf_path}")
        results, score, level = process_verification_optimized(pdf_path, doc_type)
        
        print(f"\n📊 Final Results:")
        print(f"Score: {score:.1f}%")
        print(f"Level: {level}")
        print(f"Total items: {len(results)}")
        print(f"Found items: {len([r for r in results if r['status'] == 'OK'])}")
    else:
        print("Usage: python main.py <pdf_file> [doc_type]")
        print("Example: python main.py document.pdf BAUT")
        test_verification_optimized()
