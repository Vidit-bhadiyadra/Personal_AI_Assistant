import re

from agent.router import SemanticRouter
from agent.memory import ConversationMemory
from agent.rag import RAG

from tools.calculator import calculator
from tools.weather import weather
from tools.search import search
from tools.database import database
from tools.document_search import document_search, find_relevant_chunks


class PersonalAgent:
    """Personal AI Assistant with tools and persistent memory."""

    def __init__(self):
        print("Starting Personal AI Assistant...")

        self.router = SemanticRouter()
        self.memory = ConversationMemory()

        print("DEBUG: memory type =", type(self.memory))
        print("DEBUG: memory file =", __import__(   
            type(self.memory).__module__,
            fromlist=[""]
        ).__file__)
        print("DEBUG: has remember_request =", hasattr(
            self.memory, "remember_request"
        ))

        self.rag = RAG()

        self.tools = {
            "calculator": calculator,
            "weather": weather,
            "search": search,
            "database": database,
            "document_search": document_search,
        }

    # --------------------------------------------------
    # Common response handler
    # --------------------------------------------------

    def respond(self, response):
        response = str(response)
        self.memory.add_message("assistant", response)
        return response

    
    # --------------------------------------------------
    # Calculator helpers 
    # --------------------------------------------------

    def extract_math_expression(self, user_input):
        text = user_input.lower().strip()

        # Handle: "15 percent of 800" and "15% of 800"
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:percent|per cent|%)\s+of\s+(\d+(?:\.\d+)?)",
            text
        )

        if match:
            percentage = match.group(1)
            number = match.group(2)
            return f"({percentage} / 100) * {number}"

        # Handle: "50000 * 2%"
        match = re.search(
            r"(\d+(?:\.\d+)?)\s*%\s*(?=[+\-*/)]|$)",
            text
        )

        if match:
            percentage = match.group(1)
            text = text[:match.start()] + f"({percentage} / 100)" + text[match.end():]

        # Convert written arithmetic operators.
        replacements = {
            "multiplied by": "*",
            "times": "*",
            "divided by": "/",
            "plus": "+",
            "minus": "-",
        }

        for word, operator in replacements.items():
            text = text.replace(word, operator)

        # Remove common natural-language prefixes.
        text = re.sub(
            r"^(what is|calculate|compute|solve|tell me)\s+",
            "",
            text
        )

        text = text.rstrip("?.! ")

        # Accept only arithmetic expressions.
        if not re.fullmatch(r"[0-9\s.+\-*/()%]+", text):
            return None

        return text.strip()

    def is_math_request(self, user_input):
        text = user_input.lower().strip()

        # Percentage questions.
        if re.search(
            r"\d+(?:\.\d+)?\s*(?:percent|per cent|%)\s+of\s+\d+(?:\.\d+)?",
            text
        ):
            return True

        # Basic arithmetic expressions.
        if re.search(
            r"\d+(?:\.\d+)?\s*(?:\+|-|\*|/|plus|minus|times|multiplied by|divided by)\s*\d",
            text
        ):
            return True

        return False

    # --------------------------------------------------
    # Weather helper
    # --------------------------------------------------

    def extract_city(self, text):
        text = text.strip()

        patterns = [
            r"(?:weather|temperature|rain|raining|sunny)"
            r"\s+(?:in|at|of)\s+(.+)",
            r"(.+?)\s+(?:weather|temperature|rain|raining|sunny)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)

            if not match:
                continue

            city = match.group(1).strip()
            city = re.sub(r"[?.!,]+$", "", city)

            city = re.sub(
                r"\b(today|now|currently|please)\b",
                "",
                city,
                flags=re.IGNORECASE,
            ).strip()

            if city:
                return city.title()

        return None

    # --------------------------------------------------
    # Memory helpers
    # --------------------------------------------------

    def get_all_saved_facts(self):
        facts = self.memory.search_saved_facts()

        if not facts:
            return None

        lines = []

        for fact in facts:
            key = str(fact.get("fact_key", "")).replace("_", " ")
            value = fact.get("fact_value", "")

            if key and value is not None:
                lines.append(f"{key}: {value}")

        return "\n".join(lines) if lines else None

    def find_saved_fact(self, *queries):
        for query in queries:
            facts = self.memory.search_saved_facts(query)

            if facts:
                return facts

        return []

    def _get_exact_fact(self, keys):
        """Find a saved fact by its exact key."""

        facts = self.memory.search_saved_facts()

        normalized_keys = {
            key.lower().replace("_", " ").strip()
            for key in keys
        }

        for fact in facts:
            key = str(
                fact.get("fact_key", "")
            ).lower().replace("_", " ").strip()

            value = str(fact.get("fact_value", "")).strip()

            if key in normalized_keys and value:
                return value

        return None

    def handle_memory_question(self, user_input):
        """Answer questions about saved facts and conversation history."""

        text = user_input.lower().strip()

        # 1. First user request.
        if re.search(
            r"\b(what was my first request|"
            r"what did i ask first|"
            r"what was the first thing i asked)\b",
            text,
        ):
            first_request = self.memory.get_first_user_request()

            if first_request:
                return f"Your first request was: {first_request}"

            return "I don't have your first request saved yet."

        # 2. Recent conversation.
        if re.search(
            r"\b(what did we discuss recently|"
            r"show recent conversation|"
            r"show my recent conversation|"
            r"show recent history|"
            r"summarize our conversation|"
            r"summarize our previous conversation|"
            r"show conversation summary)\b",
            text,
        ):
            recent = self.memory.get_recent_conversation(limit=10)

            if recent:
                return f"Here is our recent conversation:\n{recent}"

            return "I don't have recent conversation history saved."

        # 3. Previous request.
        if re.search(
            r"\b(what was my last request|"
            r"what did i ask previously|"
            r"what did i ask before this|"
            r"what was my previous question)\b",
            text,
        ):
            recent = self.memory.get_recent_conversation(limit=10)

            if recent:
                return f"Here is our recent conversation:\n{recent}"

            return "I couldn't find an earlier request."

        # 4. Project questions.
        if re.search(
            r"\b(what project am i developing|"
            r"which project am i developing|"
            r"what project am i working on|"
            r"which project am i working on|"
            r"what is my project|"
            r"what's my project|"
            r"what project am i building|"
            r"what am i developing|"
            r"what am i building)\b",
            text,
        ):
            value = self._get_exact_fact(
                ("project_name", "project")
            )

            if value:
                return f"You are developing: {value}"

            return "I don't have your project name saved in memory yet."

        # 5. Favorite things.
        favorite_match = re.search(
            r"\bwhat(?:'s| is)\s+my\s+favorite\s+"
            r"([a-zA-Z _-]+?)[?.!]*$",
            text,
        )
        
        if favorite_match:
            favorite_item = favorite_match.group(1).strip()
            topic = favorite_item.replace(" ", "_")

            value = self._get_exact_fact((
                f"favorite {favorite_item}",
                f"favourite {favorite_item}",
                f"favorite_{topic}",
                f"favourite_{topic}",
            ))

            if value:
                return f"Your favorite {favorite_item} is {value}."

            return (
                f"I don't have your favorite {favorite_item} "
                "saved in memory."
            )

        # 6. Goals.
        if re.search(
            r"\b(what are my goals|what is my goal|"
            r"what am i trying to achieve|what are my plans)\b",
            text,
        ):
            value = self._get_exact_fact(("goals", "goal"))

            if value:
                return f"Your goal is: {value}"

            return "I don't have your goals saved in memory yet."

        # 7. Programming language.
        if re.search(
            r"\b(what programming language do i use|"
            r"which programming language do i use|"
            r"what programming language am i using|"
            r"which programming language am i using|"
            r"what language do i use|"
            r"what language am i using|"
            r"what language do i code in|"
            r"what is my programming language|"
            r"what's my programming language)\b",
            text,
        ):
            value = self._get_exact_fact(
                ("programming_language", "language")
            )

            if value:
                return f"You use {value}."

            return "I don't have your programming language saved yet."

        # 8. Learning questions.
        # Resolve this topic explicitly instead of scoring every fact.
        if re.search(
            r"\bwhat\s+(?:am\s+i|do\s+i)\s+"
            r"(?:currently\s+)?(?:learning|studying)\b",
            text,
        ):
            value = self._get_exact_fact((
                "learning",
                "learning_topic",
                "what_i_am_learning",
                "study_topic",
            ))

            if value and value.lower() not in {
                "learning",
                "unknown",
                "none",
                "null",
                "what am i learning",
            }:
                return f"You are learning: {value}."

            return (
                "I couldn't find what you're learning in my "
                "saved facts yet."
            )

        # 9. All saved personal facts.
        if re.search(
            r"\b(what do you know about me|"
            r"tell me what you know about me|"
            r"what facts do you know about me|"
            r"what do you remember about me|"
            r"what have you remembered about me|"
            r"tell me about myself|"
            r"what are my saved facts|"
            r"show my saved facts)\b",
            text,
        ):
            facts_text = self.get_all_saved_facts()

            if facts_text:
                return f"Here is what I remember about you:\n{facts_text}"

            summary = self.memory.get_summary()

            if summary:
                return summary

            return "I don't have any personal facts saved yet."

        # 10. Generic personal fact question.
        # Only answer when the topic overlaps a saved key/value.
        if re.search(
            r"\b(what am i|what do i|what have i|"
            r"where do i|where am i|which .* do i)\b",
            text,
        ):
            facts = self.memory.search_saved_facts()

            query_words = set(re.findall(r"[a-zA-Z0-9]+", text))

            ignored_words = {
                "what", "am", "is", "are", "do", "does",
                "my", "i", "me", "you", "your", "the",
                "a", "an", "about", "remember", "know",
                "currently",
            }

            best_fact = None
            best_score = 0

            for fact in facts:
                key = str(
                    fact.get("fact_key", "")
                ).lower().replace("_", " ")

                value = str(
                    fact.get("fact_value", "")
                ).lower()

                fact_words = set(
                    re.findall(r"[a-zA-Z0-9]+", key + " " + value)
                )

                overlap = (
                    query_words - ignored_words
                ) & fact_words

                if len(overlap) > best_score:
                    best_score = len(overlap)
                    best_fact = fact

            if best_fact and best_score > 0:
                key = str(
                    best_fact.get("fact_key", "")
                ).replace("_", " ")

                value = best_fact.get("fact_value", "")

                return f"I remember that {key}: {value}."

        # 11. Generic "what is my..." question.
        generic_patterns = [
            r"\bwhat is my ([a-zA-Z0-9 _-]+?)[?.!]*$",
            r"\bwhat's my ([a-zA-Z0-9 _-]+?)[?.!]*$",
            r"\bdo you remember my ([a-zA-Z0-9 _-]+?)[?.!]*$",
            r"\bwhat do you know about my ([a-zA-Z0-9 _-]+?)[?.!]*$",
        ]

        for pattern in generic_patterns:
            match = re.search(pattern, text)

            if not match:
                continue

            fact_topic = match.group(1).strip(" ?.!").replace("_", " ")

            if not fact_topic:
                continue

            facts = self.find_saved_fact(fact_topic)

            for fact in facts:
                key = str(
                    fact.get("fact_key", "")
                ).lower().replace("_", " ").strip()

                value = str(fact.get("fact_value", "")).strip()

                if value and (fact_topic in key or key in fact_topic):
                    return f"Your {key} is {value}."

            return f"I couldn't find your {fact_topic} in saved memory."

        return None

    # --------------------------------------------------
    # Customer context
    # --------------------------------------------------

    def remember_customer_from_result(self, result):
        match = re.search(
            r"^\s*Name:\s*(.+?)\s*$",
            str(result),
            re.IGNORECASE | re.MULTILINE,
        )

        if match and "No customer found" not in str(result):
            customer_name = match.group(1).strip()

            if customer_name:
                self.memory.set_context(
                    "last_customer_name",
                    customer_name,
                )

                self.memory.remember_customer(
                    customer_name,
                    {"name": customer_name},
                )

                print(
                    f"[Remembered customer: {customer_name}]"
                )
    
    def resolve_customer_reference(self, user_input):
        """
        Resolve follow-up questions using the previously found customer.
        Preserve the requested field, such as city, email, or name.
        """

        customer_name = self.memory.get_context("last_customer_name")

        if not customer_name:
            return user_input

        text = user_input.lower().strip()

        # Never rewrite update commands as lookup requests.
        if re.search(
            r"\b(update|change|modify|edit|set)\b",
            text
        ):
            return user_input

        reference_phrases = [
            "that customer",
            "this customer",
            "the customer",
            "that customer's",
            "this customer's",
            "their orders",
            "their order",
            "that person's orders",
            "his email",
            "her email",
            "their email",
            "his phone",
            "her phone",
            "their phone",
            "his name",
            "her name",
            "their name",
            "his city",
            "her city",
            "their city",
            "his address",
            "her address",
            "their address",
            "his details",
            "her details",
            "their details",
            "his order",
            "her order",
            "his purchases",
            "her purchases",
            "his customer id",
            "her customer id",
            "their customer id",
            "his id",
            "her id",
            "their id",
        ]

        if not any(phrase in text for phrase in reference_phrases):
            return user_input

        if re.search(r"\bcustomer\s+id\b|\bid\b", text):
                    return f"find customer id for customer {customer_name}"

        # Orders and purchases
        if re.search(r"\b(orders?|purchases?)\b", text):
            return f"find orders for customer {customer_name}"

        # Email
        if re.search(r"\b(e-?mail)\b", text):
            return f"find email for customer {customer_name}"

        # City
        if re.search(r"\b(city|town)\b", text):
            return f"find city for customer {customer_name}"

        # Phone
        if re.search(r"\b(phone|mobile|telephone|contact number)\b", text):
            return f"find phone for customer {customer_name}"

        # Address
        if re.search(r"\baddress\b", text):
            return f"find address for customer {customer_name}"

        # Name
        if re.search(r"\bname\b", text):
            return f"find name for customer {customer_name}"

        # General customer details
        if re.search(r"\b(details|information)\b", text):
            return f"find customer {customer_name}"

        return re.sub(
            r"\b(that|this|the)\s+customer\b",
            f"customer {customer_name}",
            user_input,
            flags=re.IGNORECASE,
        )

    # --------------------------------------------------
    # Database request handling
    # --------------------------------------------------

    
    
    def handle_database_request(self, request):
        text = request.lower().strip()
        customer_name = self.memory.get_context("last_customer_name")

        # Preserve update commands exactly as received.
        is_update_request = bool(
            re.search(
                r"\b(update|change|modify|edit|set)\b",
                text
            )
        )

        # Rewrite only ordinary customer lookup follow-ups.
        if customer_name and not is_update_request:
            if re.search(r"\b(customer\s+id|id)\b", text):
                request = f"find customer id for customer {customer_name}"

            elif re.search(r"\b(email|e-mail)\b", text):
                request = f"find email for customer {customer_name}"

            elif re.search(r"\b(city|town)\b", text):
                request = f"find city for customer {customer_name}"

            elif re.search(r"\bname\b", text):
                request = f"find name for customer {customer_name}"

            elif re.search(r"\b(phone|mobile|telephone)\b", text):
                request = f"find phone for customer {customer_name}"

            elif re.search(r"\baddress\b", text):
                request = f"find address for customer {customer_name}"

        print(f"[Database request sent: {request}]")

        result = self.tools["database"].invoke({"request": request})
        result = str(result)

        if "__NEEDS_CUSTOMER_NAME__" in result:
            self.memory.set_context("pending_request", request)
            self.memory.ask_for("customer_name")

            clean_result = result.replace(
                "__NEEDS_CUSTOMER_NAME__", ""
            ).strip()

            return self.respond(clean_result)

        self.remember_customer_from_result(result)
        self.memory.remember_intent("database")

        return self.respond(result)

    
    def handle_pending_customer_name(self, user_input):
        customer_name = user_input.strip()
        original_request = self.memory.get_context("pending_request")

        if not customer_name:
            return self.respond("Please provide a customer name.")

        if not original_request:
            self.memory.clear_waiting()
            self.memory.set_context("pending_request", None)

            return self.respond(
                "I couldn't recover the pending request. Please ask again."
            )

        original_lower = original_request.lower()

        # Preserve the original database operation.
        if re.search(
            r"\b(latest|last|recent)\s+order\b",
            original_lower
        ):
            database_request = (
                f"latest order for customer {customer_name}"
            )

        elif re.search(
            r"\b(total purchase|total purchases|total purchase amount|"
            r"total amount|how much has|how much did)\b",
            original_lower
        ):
            database_request = (
                f"total purchase for customer {customer_name}"
            )

        elif re.search(
            r"\b(order history|purchase history|customer orders|"
            r"orders|purchases)\b",
            original_lower
        ):
            database_request = (
                f"find orders for customer {customer_name}"
            )

        else:
            database_request = (
                f"{original_request} for customer {customer_name}"
            )

        self.memory.clear_waiting()
        self.memory.set_context("pending_request", None)
        self.memory.set_context("last_customer_name", customer_name)

        self.memory.remember_customer(
            customer_name,
            {"name": customer_name},
        )

        print("[Using previous conversation context]")

        return self.handle_database_request(database_request)
        
    def handle_memory_update(self, user_input):
            """Handle explicit updates and deletions of saved facts."""

            text = user_input.strip()

            # Change/update a fact:
            # "Change my favorite color to green"
            # "Update my learning to Java development"
            patterns = [
                r"^(?:please\s+)?change my (.+?) to (.+?)[.!]?$",
                r"^(?:please\s+)?update my (.+?) to (.+?)[.!]?$",
                r"^(?:please\s+)?remember that my (.+?) is (.+?)[.!]?$",
            ]

            for pattern in patterns:
                match = re.match(pattern, text, re.IGNORECASE)

                if match:
                    key = match.group(1).strip()
                    value = match.group(2).strip()

                    # Map natural language to your existing fact keys.
                    key_aliases = {
                        "learning": "learning",
                        "programming language": "programming_language",
                        "project name": "project_name",
                        "favorite food": "favorite_food",
                        "favorite color": "favorite_color",
                        "goal": "goals",
                    }

                    normalized_key = key.lower().replace("_", " ")
                    normalized_key = normalized_key.replace("favourite", "favorite")
                    normalized_key = normalized_key.replace("colour", "color")
                    normalized_key = key_aliases.get(
                        normalized_key, normalized_key
                    )

                    if not value:
                        return "Please tell me the new value to remember."

                    success = self.memory.update_fact(
                        normalized_key, value
                    )

                    if success:
                        return (
                            f"I've updated your {key} to {value}."
                        )

                    return "I couldn't update that memory."

            # Forget/delete a saved fact:
            # "Forget my favorite color"
            # "Delete my favorite food"
            match = re.match(
                r"^(?:please\s+)?(?:forget|delete) my (.+?)[.!]?$",
                text,
                re.IGNORECASE,
            )

            if match:
                key = match.group(1).strip().lower()
                key = key.replace("favourite", "favorite")
                key = key.replace("colour", "color")

                key_aliases = {
                    "learning": "learning",
                    "programming language": "programming_language",
                    "project name": "project_name",
                    "favorite food": "favorite_food",
                    "favorite color": "favorite_color",
                    "goal": "goals",
                }

                key = key_aliases.get(key, key)

                if self.memory.delete_fact(key):
                    return f"I've forgotten your {match.group(1)}."

                return f"I couldn't find a saved fact for {match.group(1)}."

            # "I no longer like pizza"
            match = re.match(
                r"^(?:i no longer like|i don't like|i do not like) "
                r"(.+?)[.!]?$",
                text,
                re.IGNORECASE,
            )

            if match:
                old_value = match.group(1).strip()
                current_food = self.memory.get_fact("favorite_food")

                if current_food and current_food.lower() == old_value.lower():
                    self.memory.delete_fact("favorite_food")
                    return (
                        f"I've removed {old_value} as your favorite food."
                    )

                return (
                    f"I couldn't find {old_value} as your saved favorite food. "
                    "Your other memories are unchanged."
                )

            return None

    
    
    def handle_multi_step_request(self, user_input):
        """Handle a calculation and weather lookup in one request."""

        text = user_input.lower()

        has_weather = bool(
            re.search(r"\b(weather|temperature|rain|raining)\b", text)
        )
        has_math = self.is_math_request(text)

        if not (has_weather and has_math):
            return None

        # Extract only the arithmetic portion before the weather request.
        math_text = re.split(
            r"\band\b|\bthen\b|,",
            user_input,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]

        # Remove common introductory words.
        math_text = re.sub(
            r"^(please\s+)?(calculate|compute|what is|what's|"
            r"tell me)\s+",
            "",
            math_text.strip(),
            flags=re.IGNORECASE,
        )

        expression = self.extract_math_expression(math_text)

        if not expression:
            return self.respond(
                "I couldn't extract the calculation. "
                "Please try a simpler format, such as "
                "'Calculate 25 plus 25 and tell me the weather in Surat.'"
            )

        # Step 1: Calculate.
        calculation = str(
            self.tools["calculator"].invoke({
                "expression": expression
            })
        )

        if "Calculation error" in calculation:
            return self.respond(calculation)

        # Step 2: Get weather for the city.
        city = self.extract_city(user_input)

        if not city:
            return self.respond(
                f"Calculation result: {calculation}\n"
                "Please specify a city for the weather lookup."
            )

        try:
            weather_result = self.tools["weather"].invoke({
                "city": city
            })
        except Exception as error:
            weather_result = f"Weather lookup failed: {error}"

        self.memory.remember_intent("multi_step")

        # Step 3: Combine results.
        return self.respond(
            f"Calculation result: {calculation}\n\n"
            f"Weather result for {city}:\n{weather_result}"
        )

    def handle_order_discount_request(self, user_input):
        """Find a customer's latest order and calculate a discount."""

        text = user_input.lower()

        # Do not intercept all-customers report requests.
        report_phrases = [
            "order summary report",
            "customer-wise order report",
            "overall order report",
            "all customers report",
            "all customer orders",
            "summary report for all customers",
            "generate order report",
            "create order report",
            "generate an order summary report",
            "show me all customers and their total purchases",
            "all customers and their total purchases",
            "total purchases of all customers",
            "orders summary for all customers",
            "all customers and their total orders",
            "total orders of all customers"
        ]

        if any(phrase in text for phrase in report_phrases):
            return None

        # Detect order and discount requests.
        has_order = bool(
            re.search(
                r"\b(latest order|last order|order)\b",
                text
            )
        )

        has_discount = bool(
            re.search(
                r"\b(discount|off)\b",
                text
            )
        )

        if not (has_order and has_discount):
            return None

        # Extract discount percentage.
        discount_match = re.search(
            r"(\d+(?:\.\d+)?)\s*%",
            text
        )

        if not discount_match:
            return self.respond(
                "Please specify the discount percentage, "
                "for example: 10% discount."
            )

        discount_percent = float(discount_match.group(1))

        if not 0 <= discount_percent <= 100:
            return self.respond(
                "The discount percentage must be between 0 and 100."
            )

        # Extract explicitly provided customer name.
        name_match = re.search(
            r"\bfor\s+customer\s+([a-zA-Z][a-zA-Z '-]*?)"
            r"(?=\s+(?:and|with|get|find|retrieve|apply)\b|[,?.!]|$)",
            user_input,
            re.IGNORECASE,
        )

        if not name_match:
            name_match = re.search(
                r"\bcustomer\s+([a-zA-Z][a-zA-Z '-]*?)"
                r"(?=\s+(?:and|with|get|find|retrieve|apply)\b|[,?.!]|$)",
                user_input,
                re.IGNORECASE,
            )

        if not name_match:
            name_match = re.search(
                r"\bfor\s+([a-zA-Z][a-zA-Z '-]*?)"
                r"(?=\s+(?:latest|last)\s+order\b|[,?.!]|$)",
                user_input,
                re.IGNORECASE,
            )

        # Explicit customer name has priority over memory.
        if name_match:
            customer_name = name_match.group(1).strip()
        else:
            customer_name = self.memory.get_context(
                "last_customer_name"
            )

        if not customer_name:
            return self.respond(
                "Please include the customer name in your request."
            )

        # Retrieve the latest order.
        database_request = (
            f"find the latest order for customer {customer_name}"
        )

        try:
            order_result = str(
                self.tools["database"].invoke({
                    "request": database_request
                })
            )
        except Exception as error:
            return self.respond(
                f"I couldn't retrieve the order: {error}"
            )

        # Check database response.
        if (
            "no order found" in order_result.lower()
            or "no orders found" in order_result.lower()
            or "no customer found" in order_result.lower()
            or "customer not found" in order_result.lower()
        ):
            return self.respond(order_result)

        # Extract order amount.
        amount_match = re.search(
            r"\bAmount\s*:\s*[₹$]?\s*"
            r"([\d,]+(?:\.\d{1,2})?)",
            order_result,
            re.IGNORECASE,
        )

        if not amount_match:
            return self.respond(
                "I found an order, but couldn't identify its amount.\n"
                + order_result
            )

        amount = float(
            amount_match.group(1).replace(",", "")
        )

        # Calculate discount using Python.
        discount_amount = (
            amount * discount_percent / 100
        )

        final_amount = amount - discount_amount

        # Remember the explicitly identified customer.
        self.memory.set_context(
            "last_customer_name",
            customer_name
        )

        self.memory.remember_intent(
            "database_discount"
        )

        # Return the result without duplicating the order heading.
        return self.respond(
            f"{order_result}\n\n"
            f"Discount: {discount_percent:g}%\n"
            f"Discount amount: ₹{discount_amount:,.2f}\n"
            f"Final amount after discount: ₹{final_amount:,.2f}"
        )
    
    def handle_total_order_value(self, user_input):
        """Find a customer's orders and calculate their total value."""

        text = user_input.lower()

        # Do not intercept all-customers report requests.
        report_phrases = [
            "order summary report",
            "customer-wise order report",
            "overall order report",
            "all customers report",
            "all customer orders",
            "summary report for all customers",
            "generate order report",
            "create order report",
            "generate an order summary report",
            "show me all customers and their total purchases",
            "all customers and their total purchases",
            "total purchases of all customers",
            "orders summary for all customers",
            "all customers and their total orders",
            "total orders of all customers"
        ]

        if any(phrase in text for phrase in report_phrases):
            return None

        # Handle requests asking for the total of all orders.
        has_orders = (
            "order" in text or "orders" in text
        )

        has_total = any(
            phrase in text
            for phrase in [
                "total",
                "sum",
                "combined value",
                "total value",
                "add up"
            ]
        )

        if not (has_orders and has_total):
            return None

        # Extract the customer name.
        name_match = re.search(
            r"\bcustomer\s+([a-zA-Z][a-zA-Z '-]*?)"
            r"(?=,|\s+and\b|\s+then\b|$)",
            user_input,
            re.IGNORECASE,
        )

        if not name_match:
            name_match = re.search(
                r"\bfor\s+([a-zA-Z][a-zA-Z '-]*?)"
                r"(?=\s+and\b|\s+with\b|$)",
                user_input,
                re.IGNORECASE,
            )

        if name_match:
            customer_name = name_match.group(1).strip()
        else:
            customer_name = self.memory.get_context(
                "last_customer_name"
            )

        if not customer_name:
            return self.respond(
                "Please specify the customer name."
            )

        # Step 1: Retrieve all orders for the customer.
        database_request = (
            f"find all orders for customer {customer_name}"
        )

        try:
            order_result = str(
                self.tools["database"].invoke({
                    "request": database_request
                })
            )
        except Exception as error:
            return self.respond(
                f"Could not retrieve orders: {error}"
            )

        # Stop if the database did not find any orders.
        if (
            "no orders found" in order_result.lower()
            or "no order found" in order_result.lower()
            or "no customer found" in order_result.lower()
        ):
            return self.respond(order_result)

        # Step 2: Extract each order amount.
        amounts = re.findall(
            r"\bAmount\s*:\s*[₹$]?\s*"
            r"([\d,]+(?:\.\d{1,2})?)",
            order_result,
            re.IGNORECASE,
        )

        # Also support the format:
        # Amount: ₹52000.00 or | Amount: ₹52000.00
        if not amounts:
            amounts = re.findall(
                r"\bAmount\s*:\s*[₹$]?\s*"
                r"([\d,]+(?:\.\d{1,2})?)",
                order_result,
                re.IGNORECASE,
            )

        if not amounts:
            return self.respond(
                "I found the orders but couldn't extract their amounts.\n"
                + order_result
            )

        amount_values = [
            float(amount.replace(",", ""))
            for amount in amounts
        ]

        # Step 3: Calculate the total using the calculator tool.
        expression = " + ".join(
            str(amount) for amount in amount_values
        )

        try:
            total_result = self.tools["calculator"].invoke({
                "expression": expression
            })
        except Exception as error:
            return self.respond(
                f"Could not calculate the total: {error}"
            )

        try:
            total_amount = float(str(total_result).replace(",", ""))
        except (ValueError, TypeError):
            return self.respond(
                f"Orders were retrieved, but the total was "
                f"not a valid number: {total_result}"
            )

        self.memory.remember_intent("database_order_total")

        return self.respond(
            f"Orders for {customer_name}:\n"
            f"{order_result}\n\n"
            f"Number of orders: {len(amount_values)}\n"
            f"Total order value: ₹{total_amount:,.2f}"
        )

    
    def handle_order_analytics(self, user_input):
        """Handle order count, average value, and most expensive order."""

        text = user_input.lower()

        report_phrases = [
            "order summary report",
            "customer-wise order report",
            "overall order report",
            "all customers report",
            "all customer orders",
            "summary report for all customers",
            "generate order report",
            "create order report",
            "generate an order summary report",
            "show me all customers and their total purchases",
            "all customers and their total purchases",
            "total purchases of all customers",
            "orders summary for all customers",
            "create an order summary for everyone"
        ]

        if any(phrase in text for phrase in report_phrases):
            return None

        # Detect the analytics requested by the user.
        asks_count = bool(
            re.search(
                r"\b(count|how many|number of)\b",
                text
            )
        )

        asks_average = bool(
            re.search(
                r"\b(average|avg|mean)\b",
                text
            )
        )

        asks_most_expensive = bool(
            re.search(
                r"\b(most expensive|highest value|highest priced|largest order)\b",
                text
            )
        )

        if not (asks_count or asks_average or asks_most_expensive):
            return None

        if not re.search(r"\b(order|orders|purchase|purchases)\b", text):
            return None

        # Extract the customer name.
        name_match = re.search(
            r"\bcustomer\s+([a-zA-Z][a-zA-Z '-]*?)"
            r"(?=,|\s+and\b|\s+with\b|$)",
            user_input,
            re.IGNORECASE,
        )

        if not name_match:
            name_match = re.search(
                r"\bfor\s+([a-zA-Z][a-zA-Z '-]*?)"
                r"(?=\s+and\b|\s+with\b|$)",
                user_input,
                re.IGNORECASE,
            )

        if name_match:
            customer_name = name_match.group(1).strip()
        else:
            customer_name = self.memory.get_context(
                "last_customer_name"
            )

        if not customer_name:
            return self.respond(
                "Please specify the customer name, "
                "for example: Count orders for Vidit."
            )

        # Retrieve all orders using the existing database tool.
        database_request = (
            f"find all orders for customer {customer_name}"
        )

        try:
            order_result = str(
                self.tools["database"].invoke({
                    "request": database_request
                })
            )
        except Exception as error:
            return self.respond(
                f"Could not retrieve orders: {error}"
            )

        if (
            "no orders found" in order_result.lower()
            or "no order found" in order_result.lower()
            or "no customer found" in order_result.lower()
        ):
            return self.respond(order_result)

        # Extract amounts from the database output.
        amounts = re.findall(
            r"\bAmount\s*:\s*[₹$]?\s*"
            r"([\d,]+(?:\.\d{1,2})?)",
            order_result,
            re.IGNORECASE,
        )

        if not amounts:
            return self.respond(
                "I found the orders but couldn't read their amounts.\n"
                + order_result
            )

        amount_values = [
            float(amount.replace(",", ""))
            for amount in amounts
        ]

        order_count = len(amount_values)
        total_value = sum(amount_values)
        average_value = total_value / order_count
        most_expensive_value = max(amount_values)

        # Build the response for the requested analytics.
        results = [f"Order analytics for {customer_name}:"]

        if asks_count:
            results.append(f"Number of orders: {order_count}")

        if asks_average:
            results.append(
                f"Average order value: ₹{average_value:,.2f}"
            )

        if asks_most_expensive:
            results.append(
                f"Most expensive order amount: "
                f"₹{most_expensive_value:,.2f}"
            )

        results.append(f"Total order value: ₹{total_value:,.2f}")

        self.memory.remember_intent("database_order_analytics")

        return self.respond("\n".join(results))


    # --------------------------------------------------
    # Main request processing
    # --------------------------------------------------
    
    def _process_request(self, user_input):
        user_input = user_input.strip()

        if not user_input:
            return ""

        # Step 1: Handle combined calculation and weather requests.
        multi_step_response = self.handle_multi_step_request(user_input)

        if multi_step_response is not None:
            return multi_step_response

        # Step 2: Handle order-discount requests.
        discount_response = self.handle_order_discount_request(
            user_input
        )

        if discount_response is not None:
            return discount_response

        # Handle order analytics requests.
        analytics_response = self.handle_order_analytics(
            user_input
        )

        if analytics_response is not None:
            return analytics_response

        # Handle requests to total all customer orders.
        total_response = self.handle_total_order_value(
            user_input
        )

        if total_response is not None:
            return total_response

        # Step 1: Handle explicit memory updates/deletions.
        memory_update_response = self.handle_memory_update(user_input)

        if memory_update_response is not None:
            return self.respond(memory_update_response)

        # Step 2: Memory questions.
        memory_answer = self.handle_memory_question(user_input)

        if memory_answer is not None:
            return self.respond(memory_answer)

        # Step 3: Customer references.
        text_before_resolution = user_input.lower().strip()

        # Do not rewrite update commands as lookup requests.
        is_update_request = bool(
            re.search(
                r"\b(update|change|modify|edit|set)\b",
                text_before_resolution
            )
        )

        if not is_update_request:
            resolved_input = self.resolve_customer_reference(user_input)

            if resolved_input != user_input:
                print("[Using previous customer context]")
                user_input = resolved_input

        text = user_input.lower().strip()

        # Step 4: Explicit memory statements.
        memory_phrases = (
            "remember that ",
            "remember ",
            "remeber that ",
            "remeber ",
            "rember that ",
            "my project is called ",
            "my favorite ",
            "my favourite ",
            "i prefer ",
            "i am using ",
            "i'm using ",
        )

        if text.startswith(memory_phrases):
            return self.respond(
                "Got it! I'll keep this information in memory: "
                + user_input
            )

        
        # Step 5: Detect arithmetic and general information requests.

        if self.is_math_request(text):

            route_result = {
                "route": "calculator",
                "score": 1.0,
                "reason": "Direct math detection",
                "second_score": 0.0,
            }

        elif re.search(
            r"\b(what is|what are|who is|who are|"
            r"explain|define|tell me about|"
            r"find information about|information about|"
            r"search for|look up|research)\b",
            text,
            re.IGNORECASE,
        ):

            route_result = {
                "route": "search",
                "score": 1.0,
                "reason": "Direct information request detection",
                "second_score": 0.0,
            }

        else:
            route_result = self.router.choose_route(user_input)


        
                # Step 6: Prioritize database and document requests.

        route = route_result["route"]
        score = route_result["score"]

        database_keywords = [
            "database",
            "customer",
            "customers",
            "order",
            "orders",
            "purchase",
            "purchases",
        ]

        update_keywords = [
            "update ",
            "change ",
            "modify ",
            "edit ",
            "set ",
        ]

        is_database_request = any(
            keyword in text for keyword in database_keywords
        )

        is_update_request = any(
            keyword in text for keyword in update_keywords
        )

        if is_database_request or is_update_request:
            route = "database"

        elif route == "unknown":
            try:
                document_results = find_relevant_chunks(
                    user_input,
                    top_k=1,
                )

                if document_results:
                    document_score = document_results[0].get("score", 0)

                    if document_score >= 0.45:
                        route = "document_search"
                        score = document_score

            except Exception as error:
                print(
                    f"[Document relevance check skipped: {error}]"
                )

        print(f"[Selected route: {route}]")

        # Step 7: Calculator.
        if route == "calculator":
            expression = self.extract_math_expression(user_input)

            print(f"[Extracted expression: {expression}]")

            if not expression:
                return self.respond(
                    "I couldn't extract a math expression. "
                    "Try something like '25 plus 25'."
                )

            result = self.tools["calculator"].invoke({
                "expression": expression
            })

            self.memory.remember_intent("calculator")
            return self.respond(result)

        # Step 8: Weather.
        if route == "weather":
            city = self.extract_city(user_input)

            if city:
                print(f"[Detected city: {city}]")
            else:
                city = input("Enter city: ").strip()

            if not city:
                return self.respond("Please provide a city name.")

            result = self.tools["weather"].invoke({
                "city": city
            })

            self.memory.remember_intent("weather")
            return self.respond(result)

        # Step 9: Web search.
        if route == "search":
            result = self.tools["search"].invoke({
                "query": user_input
            })

            self.memory.remember_intent("search")
            return self.respond(result)

        # Step 10: Database.
        if route == "database":
            print("[Using database tool]")
            return self.handle_database_request(user_input)

        # Step 11: Document search.
        if route == "document_search":
            print("[Using document search tool]")

            result = self.rag.answer(user_input)

            self.memory.remember_intent("document_search")
            return self.respond(result)

        # Step 12: Unknown request.
        if route == "unknown":
            return self.respond(
                "I'm not confident enough to choose a tool for this "
                "request. Could you clarify what you want me to do?"
            )

        return self.respond(
            "I don't know which tool should handle this request yet."
        )

    # --------------------------------------------------
    # Public entry point
    # --------------------------------------------------

    def run(self, user_input):
        user_input = user_input.strip()

        if not user_input:
            return ""

        # Email requests require an email tool.
        if re.search(
            r"\b(send|compose|write|draft)\b.*\b(email|e-mail|mail)\b",
            user_input,
            re.IGNORECASE,
        ):
            return self.respond(
                "Email sending is not configured yet. "
                "We need to connect an email tool before I can send messages."
            )

        # Handle pending customer name.
        if self.memory.waiting_for == "customer_name":
            return self.handle_pending_customer_name(user_input)

        self.memory.add_message("user", user_input)

        return self._process_request(user_input)


def create_agent():
    agent = PersonalAgent()
    return agent, agent.tools


def run_agent(user_input, model, tool_map=None):
    if isinstance(model, PersonalAgent):
        return model.run(user_input)

    raise TypeError(
        "The model argument must be the PersonalAgent "
        "returned by create_agent()."
    )