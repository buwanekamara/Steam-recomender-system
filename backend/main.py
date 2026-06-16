# backend/main.py
import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
from contextlib import asynccontextmanager
import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from surprise import Reader, Dataset, SVD

# ------------------------------------------------------------------
# Global State Container for Models and Data
# ------------------------------------------------------------------
ML_MODELS = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Handles server startup and shutdown. 
    Loads data and trains models once when the server boots up.
    """
    print("🤖 Initializing Recommendation Engine & Loading Datasets...")
    
    # Define paths to your datasets (place these files inside your backend folder)
    interactions_path = "user_interactions.csv"  # Replace with your actual user interactions csv filename
    metadata_path = "steam_metadata_full.csv"
    
    # Fallback to Mock Data if files aren't found yet so your server doesn't crash on first run
    if not os.path.exists(interactions_path) or not os.path.exists(metadata_path):
        print("⚠️ Warning: Actual datasets not found. Creating inline mock data for demonstration.")
        # Create minimal mock datasets matching your notebook structure
        df_mock = pd.DataFrame({
            'userId': [151603712, 151603712, 187117393, 187117393, 23434],
            'game': ['The Elder Scrolls V Skyrim', 'Dota 2', 'Dota 2', 'Fallout 4', 'The Elder Scrolls V Skyrim'],
            'rating': [5.0, 4.0, 5.0, 4.5, 3.0]
        })
        df_meta_mock = pd.DataFrame({
            'game': ['The Elder Scrolls V Skyrim', 'Dota 2', 'Fallout 4', 'Grand Theft Auto V', 'Counter-Strike Global Offensive'],
            'genres': ['RPG', 'Action, Strategy', 'RPG', 'Action, Adventure', 'Action'],
            'tags': ['Open World, RPG', 'MOBA, Strategy', 'Post-apocalyptic, RPG', 'Open World, Crime', 'FPS, Multiplayer']
        })
        df = df_mock
        df_metadata = df_meta_mock
    else:
        # Load your real datasets
        df = pd.read_csv(interactions_path)
        df_metadata = pd.read_csv(metadata_path)
        
        # Apply your notebook's preprocessing filtering (e.g., active users >= 5 games)
        # Assuming explicit 'rating' column has already been computed via quantiles as per your notebook
        user_counts = df['userId'].value_counts()
        active_users = user_counts[user_counts >= 5].index
        df = df[df['userId'].isin(active_users)].reset_index(drop=True)

    # --- 1. Content-Based Setup (TF-IDF) ---
    # Merge genres and tags into a unified metadata string
    df_metadata['metadata_soup'] = df_metadata['genres'].fillna('') + ' ' + df_metadata['tags'].fillna('')
    
    tfidf = TfidfVectorizer(stop_words='english')
    tfidf_matrix = tfidf.fit_transform(df_metadata['metadata_soup'])
    cosine_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
    
    # Mapping of game titles to metadata index
    indices = pd.Series(df_metadata.index, index=df_metadata['game']).drop_duplicates()

    # --- 2. Collaborative Filtering Setup (SVD) ---
    # FIX: We ensure we handle the data parsing natively through Surprise. 
    # (If you implemented a train/test split, train only on the train_df subset here to fix data leakage)
    reader = Reader(rating_scale=(1, 5))
    surprise_data = Dataset.load_from_df(df[['userId', 'game', 'rating']], reader)
    trainset = surprise_data.build_full_trainset()
    
    svd_model = SVD(n_factors=100, random_state=42)
    svd_model.fit(trainset)

    # Store everything in the global state container
    ML_MODELS["df"] = df
    ML_MODELS["df_metadata"] = df_metadata
    ML_MODELS["indices"] = indices
    ML_MODELS["cosine_sim"] = cosine_sim
    ML_MODELS["svd_model"] = svd_model
    
    print("✅ Recommendation models successfully loaded into memory!")
    yield
    # Clean up models on shutdown if necessary
    ML_MODELS.clear()

# Initialize FastAPI with the lifespan context manager
app = FastAPI(title="Steam Hybrid Recommender API", lifespan=lifespan)

# Allow Next.js frontend (running on port 3000) to communicate with this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------
# Pydantic Schemas
# ------------------------------------------------------------------
class RecommendationRequest(BaseModel):
    user_id: Optional[int] = None
    game_title: str

class RecommendationResponse(BaseModel):
    game: str
    similarity: float
    score: float

# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------
@app.post("/api/recommend", response_model=List[RecommendationResponse])
def get_recommendations(req: RecommendationRequest):
    # Extract structural references from cache
    df = ML_MODELS.get("df")
    df_metadata = ML_MODELS.get("df_metadata")
    indices = ML_MODELS.get("indices")
    cosine_sim = ML_MODELS.get("cosine_sim")
    svd_model = ML_MODELS.get("svd_model")

    # Safety check in case initialization failed
    if df is None or svd_model is None:
        raise HTTPException(status_code=503, detail="Models are loading or unavailable.")

    target_game = req.game_title.strip()

    # Verify if the game exists in our content metadata index
    if target_game not in indices:
        raise HTTPException(
            status_code=404, 
            detail=f"Game '{target_game}' was not found in the metadata catalog. Please check spelling."
        )

    # 1. Get Content-Based Similarities
    idx = indices[target_game]
    
    # Handle duplicate game titles if any exist in index mapping
    if isinstance(idx, pd.Series):
        idx = idx.iloc[0]

    sim_scores = list(enumerate(cosine_sim[idx]))
    
    # Sort items based on similarity scores (excluding the item itself)
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    sim_scores = [score for score in sim_scores if score[0] != idx]
    
    # Select the Top 30 most content-similar candidates as a candidate pool
    top_candidates = sim_scores[:30]

    # Check if this is an existing user or a Cold-Start scenario
    is_existing_user = req.user_id is not None and req.user_id in df['userId'].values

    hybrid_predictions = []

    # 2. Score and Rank candidates
    for item_idx, sim_score in top_candidates:
        candidate_game_title = df_metadata.iloc[item_idx]['game']
        
        if is_existing_user:
            # Existing User scenario: Predict user rating via collaborative SVD model
            pred = svd_model.predict(uid=req.user_id, iid=candidate_game_title)
            predicted_rating = pred.est
            
            # Combine Content Similarity and Predicted Behavior rating 
            # Normalizing SVD rating (1-5 scale mapped roughly to match scale importance)
            hybrid_score = (sim_score * 0.5) + ((predicted_rating / 5.0) * 0.5)
        else:
            # Cold-Start User scenario: Rely strictly on content vector similarity
            predicted_rating = 0.0
            hybrid_score = sim_score

        hybrid_predictions.append({
            "game": candidate_game_title,
            "similarity": float(sim_score),
            "score": float(hybrid_score)
        })

    # Sort final recommendations by the final hybrid calculated score
    hybrid_predictions = sorted(hybrid_predictions, key=lambda x: x['score'], reverse=True)

    # Return top 5 recommendations to the frontend layout
    return hybrid_predictions[:5]