
import os

from mock_llm import mock_parse_trip_request
from schemas import TripQuery


def extract_trip_query(text: str) -> TripQuery:
    mode = os.getenv("LLM_MODE", "mock").lower()

    if mode == "mock":
        raw_response = mock_parse_trip_request(text)

        if not raw_response:
            raise ValueError("The model could not understand the query")

        return TripQuery.model_validate_json(raw_response)

    raise ValueError(f"Unsupported LLM mode: {mode}")
