from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import firebase_admin
from firebase_admin import credentials, firestore

cred = credentials.Certificate("serviceAccountKey.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

app = FastAPI(title="Campus Map API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

ALLOWED_COLLECTIONS = {"academic", "other", "dining", "athletics"}


def firestore_doc_to_feature(doc):
    data = doc.to_dict()
    if not data:
        return None
    geometry = None

    if "geometry" in data and isinstance(data["geometry"], dict):
        geometry = data.pop("geometry")

    elif "geometry" in data and hasattr(data["geometry"], "latitude"):
        gp = data.pop("geometry")
        geometry = {"type": "Point", "coordinates": [gp.longitude, gp.latitude]}

    elif "location" in data and hasattr(data["location"], "latitude"):
        gp = data.pop("location")
        geometry = {"type": "Point", "coordinates": [gp.longitude, gp.latitude]}

    elif "latitude" in data and "longitude" in data:
        lat = data.pop("latitude")
        lng = data.pop("longitude")
        try:
            geometry = {"type": "Point", "coordinates": [float(lng), float(lat)]}
        except (TypeError, ValueError):
            return None

    if not geometry:
        return None

    return {"type": "Feature", "geometry": geometry, "properties": data}


@app.get("/")
async def root():
    return {"status": "ok", "message": "Campus Map API is running"}


@app.get("/api/{collection}/geojson")
async def get_geojson(collection: str):
    if collection not in ALLOWED_COLLECTIONS:
        raise HTTPException(status_code=404, detail=f"Unknown collection '{collection}'")
    try:
        docs = db.collection(collection).stream()
        features = [f for doc in docs if (f := firestore_doc_to_feature(doc))]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Firestore error: {str(e)}")
    return {"type": "FeatureCollection", "features": features}


@app.get("/api/{collection}/count")
async def get_count(collection: str):
    if collection not in ALLOWED_COLLECTIONS:
        raise HTTPException(status_code=404, detail=f"Unknown collection '{collection}'")
    docs = db.collection(collection).stream()
    return {"collection": collection, "count": sum(1 for _ in docs)}
