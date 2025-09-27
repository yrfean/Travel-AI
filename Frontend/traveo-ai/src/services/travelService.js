const API_BASE_URL = "http://127.0.0.1:8000/travel/search/";

/**
 * Fetch travel recommendations for a given natural language query.
 * @param {string} query - Natural language description of the desired trip.
 * @returns {Promise<unknown>} Travel ideas returned by the backend service.
 */
export async function searchTravelDeals(query) {
  if (!query || !query.trim()) {
    throw new Error("Search query cannot be empty.");
  }

  const url = new URL(API_BASE_URL);
  url.searchParams.set("q", query.trim());

  const response = await fetch(url.toString(), {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    let message = "Unable to fetch travel recommendations.";

    try {
      const errorBody = await response.json();
      if (errorBody?.detail) {
        message = errorBody.detail;
      }
    } catch (_error) {
      // ignore JSON parsing issues and fall back to the default message
    }

    throw new Error(message);
  }

  try {
    return await response.json();
  } catch (_error) {
    throw new Error("Received an invalid response from the travel service.");
  }
}
