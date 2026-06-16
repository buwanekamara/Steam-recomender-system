"use client";

import { useState } from "react";

export default function Home() {
  const [userId, setUserId] = useState("");
  const [gameTitle, setGameTitle] = useState("");
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const fetchRecommendations = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setResults([]);

    try {
      const response = await fetch("http://localhost:8000/api/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId ? parseInt(userId) : null,
          game_title: gameTitle,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.detail || "Failed to fetch recommendations");
      }
      
      const data = await response.json();
      setResults(data);
    } catch (err) {
      console.error(err);
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    // Background image and overlay container
    <main className="min-h-screen p-8 font-sans bg-[url('/background.jpg')] bg-cover bg-center bg-no-repeat bg-fixed relative">
      
      {/* Dark overlay to make text readable over the background image */}
      <div className="absolute inset-0 bg-black/40 z-0"></div>

      {/* Main Content Container */}
      <div className="max-w-3xl mx-auto relative z-10">
        
        {/* Header Section */}
        <div className="bg-white/95 p-8 rounded-xl shadow-md mb-8 backdrop-blur-sm">
          <h1 className="text-4xl font-extrabold mb-2 tracking-tight text-blue-600">
            Steam Recommender
          </h1>
          <p className="text-gray-600 mb-6 font-medium">
            Find your next favorite game using our Hybrid AI Engine.
          </p>

          {/* NEW: Educational Information Panel */}
          <div className="bg-blue-50 border-l-4 border-blue-500 p-4 rounded-r-lg text-sm text-gray-800">
            <h2 className="font-bold text-blue-800 text-base mb-2">How we calculate your recommendations:</h2>
            <ul className="list-disc pl-5 space-y-2">
              <li>
                <strong>Content Similarity (0.0 to 1.0):</strong> Measures how closely a game matches your favorite title purely based on its DNA (Genres and Tags like "RPG", "Multiplayer", or "Open World").
              </li>
              <li>
                <strong>Hybrid Score:</strong> Our AI combines the <em>Content Similarity</em> with a personalized rating predicted from your past play history. <br/>
                <span className="text-gray-500 italic">Note: If you leave your User ID blank, this score relies entirely on game metadata (Cold Start mode).</span>
              </li>
            </ul>
          </div>
        </div>
        
        {/* Input Form */}
        <form 
          onSubmit={fetchRecommendations} 
          className="bg-white/95 border border-gray-200 p-6 rounded-xl shadow-md mb-8 backdrop-blur-sm"
        >
          <div className="mb-4">
            <label className="block text-sm font-semibold mb-2 text-gray-700">
              User ID <span className="text-gray-400 font-normal">(Optional - leave blank for Cold Start)</span>
            </label>
            <input
              type="number"
              className="w-full border border-gray-300 p-3 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all text-gray-900"
              placeholder="e.g., 151603712"
              value={userId}
              onChange={(e) => setUserId(e.target.value)}
            />
          </div>
          
          <div className="mb-6">
            <label className="block text-sm font-semibold mb-2 text-gray-700">
              Favorite Game Title <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              className="w-full border border-gray-300 p-3 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-blue-500 outline-none transition-all text-gray-900"
              placeholder="e.g., Dota 2"
              value={gameTitle}
              onChange={(e) => setGameTitle(e.target.value)}
              required
            />
          </div>

          <button 
            type="submit" 
            disabled={loading || !gameTitle}
            className="w-full bg-blue-600 text-white font-bold py-3 px-4 rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors shadow-sm"
          >
            {loading ? "Analyzing the Matrix..." : "Get Recommendations"}
          </button>
        </form>

        {/* Error State */}
        {error && (
          <div className="bg-red-50 text-red-700 p-4 rounded-lg border border-red-200 mb-8 shadow-sm">
            <strong>Error:</strong> {error}
          </div>
        )}

        {/* Results Table */}
        {results.length > 0 && (
          <div className="bg-white/95 rounded-xl shadow-md border border-gray-200 overflow-hidden backdrop-blur-sm">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead className="bg-blue-50 border-b border-gray-200">
                  <tr>
                    <th className="p-4 font-bold text-gray-800">Recommended Game</th>
                    <th className="p-4 font-bold text-gray-800">Content Similarity</th>
                    <th className="p-4 font-bold text-blue-700">Hybrid Score</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {results.map((item, index) => (
                    <tr key={index} className="hover:bg-blue-50/50 transition-colors">
                      <td className="p-4 font-semibold text-gray-900">{item.game}</td>
                      <td className="p-4 text-gray-600">{item.similarity.toFixed(4)}</td>
                      <td className="p-4 font-bold text-blue-600">{item.score.toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </main>
  );
}