POST /api/links

  send:    { "url": "https://example.com/long" }

  success (201):
           { "code": "aB3xYz", "shortUrl": "http://localhost:5000/aB3xYz" }

  errors (all 400):
           { "error": "bad_request", "message": "Request body must be a JSON object." }
           { "error": "bad_request", "message": "Url data cannot be empty." }
           { "error": "bad_request", "message": "Url must start with http:// or https://." }

GET /<code>

  success (302):
           Redirects to the original URL via the Location header.

  errors (404):
           { "error": "not_found", "message": "Short link not found." }
