from flask import Flask, request, jsonify
from flask_cors import CORS
import json
import time
import random
import string
from datetime import datetime
import os

app = Flask(__name__)
CORS(app)  # Allows Roblox to connect

# ===== CONFIGURATION =====
ADMIN_TOKEN = "YOUR_SECRET_ADMIN_TOKEN_HERE"  # CHANGE THIS!
KEYS_FILE = "keys.json"

# ===== LOAD/SAVE KEYS =====
def load_keys():
    if os.path.exists(KEYS_FILE):
        with open(KEYS_FILE, 'r') as f:
            return json.load(f)
    return {}

def save_keys(keys):
    with open(KEYS_FILE, 'w') as f:
        json.dump(keys, f, indent=2)

# ===== INITIALIZE KEYS =====
KEYS = load_keys()

# Add a free trial if none exist
if not KEYS:
    KEYS["DOPPI-FREE-TRIAL"] = {
        "expiry": time.time() + 86400 * 7,  # 7 days
        "hwid": None,
        "tier": "basic",
        "created": time.time()
    }
    save_keys(KEYS)

# ===================================================
# API ENDPOINTS
# ===================================================

@app.route('/', methods=['GET'])
def index():
    return jsonify({
        "status": "online",
        "service": "doppi key system",
        "version": "1.0"
    })

@app.route('/validate', methods=['POST'])
def validate():
    data = request.get_json()
    key = data.get('key', '').upper().strip()
    hwid = data.get('hwid', '')
    
    if not key or not hwid:
        return jsonify({
            "valid": False,
            "reason": "Missing key or HWID"
        })
    
    # Load fresh keys
    KEYS = load_keys()
    
    if key not in KEYS:
        return jsonify({
            "valid": False,
            "reason": "Invalid key"
        })
    
    key_data = KEYS[key]
    
    # Check expiry
    if key_data["expiry"] < time.time():
        return jsonify({
            "valid": False,
            "reason": "Key expired on " + datetime.fromtimestamp(key_data["expiry"]).strftime("%Y-%m-%d")
        })
    
    # Check HWID binding
    if key_data["hwid"]:
        if key_data["hwid"] != hwid:
            return jsonify({
                "valid": False,
                "reason": "HWID mismatch - key already used on another PC"
            })
    else:
        # First activation - bind HWID
        key_data["hwid"] = hwid
        save_keys(KEYS)
        return jsonify({
            "valid": True,
            "tier": key_data["tier"],
            "first_activation": True,
            "message": "Key activated and bound to this PC"
        })
    
    # Key is valid
    return jsonify({
        "valid": True,
        "tier": key_data["tier"],
        "first_activation": False,
        "expires": datetime.fromtimestamp(key_data["expiry"]).strftime("%Y-%m-%d")
    })

@app.route('/generate', methods=['POST'])
def generate_key():
    auth = request.headers.get('X-Auth-Token')
    if auth != ADMIN_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    days = int(data.get('days', 30))
    tier = data.get('tier', 'basic')
    
    # Generate random key
    chars = string.ascii_uppercase + string.digits
    key = ""
    for i in range(16):
        if i > 0 and i % 4 == 0:
            key += "-"
        key += random.choice(chars)
    
    KEYS = load_keys()
    KEYS[key] = {
        "expiry": time.time() + 86400 * days,
        "hwid": None,
        "tier": tier,
        "created": time.time()
    }
    save_keys(KEYS)
    
    return jsonify({
        "key": key,
        "expiry_days": days,
        "tier": tier,
        "created": datetime.now().isoformat()
    })

@app.route('/keys', methods=['GET'])
def list_keys():
    auth = request.headers.get('X-Auth-Token')
    if auth != ADMIN_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401
    
    KEYS = load_keys()
    result = {}
    for k, v in KEYS.items():
        result[k] = {
            "tier": v["tier"],
            "hwid": v["hwid"] or "None",
            "expiry": datetime.fromtimestamp(v["expiry"]).strftime("%Y-%m-%d"),
            "status": "active" if v["expiry"] > time.time() else "expired",
            "activated": v["hwid"] is not None
        }
    return jsonify(result)

@app.route('/revoke', methods=['POST'])
def revoke_key():
    auth = request.headers.get('X-Auth-Token')
    if auth != ADMIN_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.get_json()
    key = data.get('key', '').upper().strip()
    
    KEYS = load_keys()
    if key in KEYS:
        del KEYS[key]
        save_keys(KEYS)
        return jsonify({"success": True, "message": "Key revoked"})
    else:
        return jsonify({"error": "Key not found"}), 404

@app.route('/stats', methods=['GET'])
def stats():
    auth = request.headers.get('X-Auth-Token')
    if auth != ADMIN_TOKEN:
        return jsonify({"error": "Unauthorized"}), 401
    
    KEYS = load_keys()
    total = len(KEYS)
    active = sum(1 for k, v in KEYS.items() if v["expiry"] > time.time())
    used = sum(1 for k, v in KEYS.items() if v["hwid"] is not None)
    
    return jsonify({
        "total_keys": total,
        "active_keys": active,
        "used_keys": used,
        "free_keys": total - used
    })

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)