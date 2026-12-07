
from sentence_transformers import SentenceTransformer
import numpy as np


class SemanticRouter:

    def __init__(self):

        print("Loading semantic router...")

        self.model = SentenceTransformer(
            "all-MiniLM-L6-v2"
        )

        # These describe tool capabilities, not individual
        # user questions.
        
        self.routes = {
            "calculator": (
                "Mathematical calculations, arithmetic, "
                "addition, subtraction, multiplication, division, "
                "percentages and numerical expressions."
            ),

            "weather": (
                "Current weather conditions in a city, "
                "whether it is raining, sunny or cloudy, "
                "temperature, humidity, wind, monsoon conditions "
                "and weather forecasts."
            ),

            
            "search": (
                "Internet and web search, finding recent online information, "
                "tutorials, news, websites, articles and online resources. "
                "Answering general knowledge questions, explaining concepts, "
                "definitions, educational topics, technologies, organizations, "
                "exams, products, and finding information about any subject."
            ),


            "database": (
                "Finding customer records by name, retrieving "
                "customer details, email addresses and cities, "
                "looking up orders, purchase history and totals, "
                "and adding, updating or deleting database records."
            ),

            "document_search": (
                "Searching local files and documents, including "
                "PDF, TXT and Word documents, for facts about "
                "company policies, employee training, benefits, "
                "leave rules and other document contents."
            )
        }


        self.route_names = list(self.routes.keys())

        descriptions = [
            self.routes[name]
            for name in self.route_names
        ]

        self.route_embeddings = self.model.encode(
            descriptions,
            normalize_embeddings=True
        )

    def choose_route(self, user_input):

        query_embedding = self.model.encode(
            user_input,
            normalize_embeddings=True
        )

        similarities = np.dot(
            self.route_embeddings,
            query_embedding
        )

        ranked_indices = np.argsort(
            similarities
        )[::-1]

        best_index = int(ranked_indices[0])
        second_index = int(ranked_indices[1])

        best_route = self.route_names[best_index]

        best_score = float(similarities[best_index])
        second_score = float(similarities[second_index])

        # These thresholds are initial settings and may need
        # tuning against your own questions.
        minimum_score = 0.25
        minimum_margin = 0.03

        if best_score < minimum_score:
            return {
                "route": "unknown",
                "score": best_score,
                "second_score": second_score,
                "reason": "Low semantic similarity"
            }

        if best_score - second_score < minimum_margin:
            return {
                "route": "unknown",
                "score": best_score,
                "second_score": second_score,
                "reason": "Ambiguous intent"
            }

        return {
            "route": best_route,
            "score": best_score,
            "second_score": second_score,
            "reason": "Best semantic match"
        }