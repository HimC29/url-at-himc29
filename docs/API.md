POST /api/links

  send:    { "url": "https://example.com/long" }

  success (201):
           { "code": "aB3xYz", "shortUrl": "https://url.himc29.dev/aB3xYz" }

  errors (all 400):
           { "error": "bad_request", "message": "Request body cannot be empty." }
           { "error": "invalid_url", "message": "Please enter a valid URL" }