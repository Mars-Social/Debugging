import logging
from typing import Optional

import requests

logger = logging.getLogger("DebuggingLocalLLM")


class LocalLLMRuntime:
    def __init__(
        self,
        model_name: str = "llama3",
        base_url: str = "http://localhost:11434",
        timeout: int = 60,
    ):
        self.model_name = model_name.strip()
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        logger.info(
            f"Initializing Local LLM Runtime using model '{self.model_name}' via Ollama at {self.base_url}..."
        )

    def generate_analysis(self, prompt: str, system_prompt: str = "") -> str:
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty.")

        endpoint = f"{self.base_url}/api/generate"

        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False,
        }

        try:
            response = requests.post(endpoint, json=payload, timeout=self.timeout)
            if response.status_code == 200:
                result = response.json()
                text: Optional[str] = result.get("response")
                return text.strip() if isinstance(text, str) and text.strip() else "No response received from the local model."

            logger.error(f"Ollama local server error: HTTP {response.status_code} - {response.text}")
            return f"Error communicating with the local AI model (HTTP {response.status_code})."
        except requests.exceptions.ConnectionError:
            logger.error(
                f"Failed to connect to Ollama at {self.base_url}. Ensure the local Ollama service is running."
            )
            return "Ollama is not running in the background."
        except requests.exceptions.Timeout:
            logger.error(f"Request to Ollama timed out after {self.timeout}s.")
            return "The local AI request timed out."
        except ValueError as e:
            logger.error(f"Invalid JSON response from Ollama: {e}")
            return "Invalid response format from the local AI model."
        except Exception as e:
            logger.error(f"Unexpected error during local AI generation: {e}")
            return "An error occurred while processing AI analysis."


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    llm = LocalLLMRuntime()
    reply = llm.generate_analysis("Greet the Debugging traders concisely.")
    logger.info(f"Test response: {reply}")
