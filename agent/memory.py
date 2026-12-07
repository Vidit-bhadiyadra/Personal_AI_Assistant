import json
import re
import requests
import mysql.connector

from datetime import datetime


# ============================================================
# CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "personal_ai_assistant",
}

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen3:1.7b"

MAX_RECENT_MESSAGES = 20
MAX_SUMMARY_LENGTH = 4000
ARCHIVE_BATCH_SIZE = 5


# ============================================================
# CONVERSATION MEMORY
# ============================================================

class ConversationMemory:

    def __init__(self):
        self.history = []
        self.summary = ""

        self.last_intent = None
        self.last_request = None
        self.waiting_for = None

        self.context = {}
        self.customers = {}

        self.create_tables()
        self.load_memory()

    # ========================================================
    # DATABASE CONNECTION
    # ========================================================

    def get_connection(self):
        return mysql.connector.connect(**DB_CONFIG)

    # ========================================================
    # CREATE TABLES
    # ========================================================

    def create_tables(self):
        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS assistant_memory_messages (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    role VARCHAR(20) NOT NULL,
                    content LONGTEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS assistant_memory_state (
                    state_key VARCHAR(100) PRIMARY KEY,
                    state_value LONGTEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS assistant_memory_facts (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    fact_key VARCHAR(255) NOT NULL UNIQUE,
                    fact_value LONGTEXT NOT NULL,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                        ON UPDATE CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS assistant_memory_context (
                    context_key VARCHAR(255) PRIMARY KEY,
                    context_value LONGTEXT
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS assistant_memory_customers (
                    customer_key VARCHAR(255) PRIMARY KEY,
                    customer_data LONGTEXT NOT NULL
                )
            """)

            connection.commit()

        finally:
            cursor.close()
            connection.close()

    # ========================================================
    # STATE
    # ========================================================

    def save_state(self, state_key, state_value):
        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            if state_value is None:
                stored_value = ""
            elif isinstance(state_value, str):
                stored_value = state_value
            else:
                stored_value = json.dumps(
                    state_value,
                    ensure_ascii=False,
                )

            cursor.execute("""
                INSERT INTO assistant_memory_state
                    (state_key, state_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    state_value = VALUES(state_value)
            """, (state_key, stored_value))

            connection.commit()

        finally:
            cursor.close()
            connection.close()

    def load_state(self, state_key, default=None):
        connection = self.get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT state_value
                FROM assistant_memory_state
                WHERE state_key = %s
            """, (state_key,))

            row = cursor.fetchone()

            return default if row is None else row["state_value"]

        finally:
            cursor.close()
            connection.close()

    def load_memory(self):
        self.summary = self.load_state(
            "conversation_summary", ""
        ) or ""

        self.last_intent = self.load_state("last_intent")
        self.last_request = self.load_state("last_request")
        self.waiting_for = self.load_state("waiting_for")

        connection = self.get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT context_key, context_value
                FROM assistant_memory_context
            """)

            self.context = {
                row["context_key"]: row["context_value"]
                for row in cursor.fetchall()
            }

            cursor.execute("""
                SELECT customer_key, customer_data
                FROM assistant_memory_customers
            """)

            self.customers = {}

            for row in cursor.fetchall():
                try:
                    self.customers[row["customer_key"]] = json.loads(
                        row["customer_data"]
                    )
                except (json.JSONDecodeError, TypeError):
                    self.customers[row["customer_key"]] = row["customer_data"]

            cursor.execute("""
                SELECT role, content, created_at
                FROM assistant_memory_messages
                ORDER BY id DESC
                LIMIT %s
            """, (MAX_RECENT_MESSAGES,))

            rows = cursor.fetchall()

            self.history = [
                {
                    "role": row["role"],
                    "content": row["content"],
                    "created_at": str(row["created_at"]),
                }
                for row in reversed(rows)
            ]

        finally:
            cursor.close()
            connection.close()

            
    # ========================================================
    # STATE HELPERS
    # ========================================================

    def remember_request(self, request):
        self.last_request = str(request)
        self.save_state("last_request", self.last_request)

    def remember_intent(self, intent):
        self.last_intent = str(intent)
        self.save_state("last_intent", self.last_intent)

    def ask_for(self, information):
        self.waiting_for = str(information)
        self.save_state("waiting_for", self.waiting_for)
        return f"Please provide {self.waiting_for}."

    def clear_waiting(self):
        self.waiting_for = None
        self.save_state("waiting_for", "")


    # ========================================================
    # ADD MESSAGES
    # ========================================================

    def add_message(self, role, content):
        content = str(content).strip()

        if not content:
            return

        role = str(role).strip().lower()

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO assistant_memory_messages
                    (role, content)
                VALUES (%s, %s)
            """, (role, content))

            connection.commit()

        finally:
            cursor.close()
            connection.close()

        self.history.append({
            "role": role,
            "content": content,
            "created_at": datetime.now().isoformat(),
        })

        if role == "user":
            clean_content = self._clean_user_message(content)

            if not self.load_state("first_user_request"):
                self.save_state("first_user_request", clean_content)

            self.remember_request(clean_content)

            if self._looks_like_personal_fact(clean_content):
                self.extract_and_save_facts(clean_content)

        self._manage_history()

    # ========================================================
    # HISTORY AND SUMMARY
    # ========================================================

    def _manage_history(self):
        if len(self.history) <= MAX_RECENT_MESSAGES:
            return

        old_messages = self.history[:ARCHIVE_BATCH_SIZE]

        text_to_summarize = "\n".join(
            f'{message["role"]}: {message["content"]}'
            for message in old_messages
        )

        updated_summary = self._update_summary(text_to_summarize)

        if not updated_summary:
            return

        self.summary = updated_summary[:MAX_SUMMARY_LENGTH]
        self.save_state("conversation_summary", self.summary)

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT id
                FROM assistant_memory_messages
                ORDER BY id ASC
                LIMIT %s
            """, (ARCHIVE_BATCH_SIZE,))

            ids = [row[0] for row in cursor.fetchall()]

            if ids:
                placeholders = ", ".join(["%s"] * len(ids))

                cursor.execute(
                    f"""
                    DELETE FROM assistant_memory_messages
                    WHERE id IN ({placeholders})
                    """,
                    ids,
                )

                connection.commit()

        finally:
            cursor.close()
            connection.close()

        self.history = self.history[ARCHIVE_BATCH_SIZE:]

    def _update_summary(self, new_conversation):
        prompt = f"""
Update the conversation summary using the new messages.

Keep important information:
- User preferences
- Project details
- User goals
- Important decisions
- Facts useful for future conversations

Be concise. Do not invent information.

Existing summary:
{self.summary}

New messages:
{new_conversation}

Return only the updated summary.
"""

        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "stream": False,
                    "think": False,
                    "options": {
                        "temperature": 0.2,
                        "num_predict": 250,
                    },
                },
                timeout=(3, 10),
            )

            response.raise_for_status()

            result = response.json()
            summary = result.get("message", {}).get("content", "").strip()

            return summary or None

        except (
            requests.RequestException,
            ValueError,
            KeyError,
            TypeError,
        ):
            return None

    # ========================================================
    # PERSONAL FACT DETECTION
    # ========================================================

    def _clean_user_message(self, message):
        message = str(message).strip()

        while message.lower().startswith("you:"):
            message = message[4:].strip()

        return message

    def _normalize_fact_key(self, key):
        key = " ".join(str(key).strip().lower().split())
        key = key.replace("colour", "color")
        key = key.replace("favourite", "favorite")
        key = re.sub(r"[^a-z0-9 _-]", "", key)
        key = re.sub(r"[\s-]+", "_", key).strip("_")

        return key

    def _looks_like_question(self, text):
        lowered = text.lower().strip()

        question_starts = (
            "what ",
            "who ",
            "where ",
            "when ",
            "why ",
            "how ",
            "which ",
            "do i ",
            "am i ",
            "can i ",
            "could i ",
            "should i ",
            "did i ",
            "have i ",
            "is my ",
            "are my ",
        )

        return (
            lowered.endswith("?")
            or lowered.startswith(question_starts)
        )

    def _looks_like_personal_fact(self, text):
        """
        Only process statements that look like personal facts.
        Do not extract facts from ordinary questions.
        """

        text = self._clean_user_message(text).strip()
        lowered = text.lower()

        if not text or self._looks_like_question(text):
            return False

        # Explicit "remember ..." statements are allowed.
        if re.match(
            r"^(remember|remeber|rember)\b",
            lowered,
        ):
            return len(text.split()) >= 3

        # Only match statements that begin with personal wording.
        patterns = [
            r"^i am\b",
            r"^i'm\b",
            r"^i work\b",
            r"^i live\b",
            r"^i prefer\b",
            r"^i want\b",
            r"^i use\b",
            r"^i like\b",
            r"^i dislike\b",
            r"^i enjoy\b",
            r"^i need\b",
            r"^i have\b",
            r"^i study\b",
            r"^i learn\b",
            r"^my project is called\b",
            r"^my favorite\b",
            r"^my favourite\b",
            r"^my goal is\b",
            r"^my goals are\b",
        ]

        return any(re.search(pattern, lowered) for pattern in patterns)

    # ========================================================
    # SIMPLE FACT EXTRACTION
    # ========================================================

    def _extract_simple_facts(self, text):
        """
        Extract common facts deterministically before using Ollama.
        Returns a dictionary of key/value pairs.
        """

        original = self._clean_user_message(text).strip()
        lowered = original.lower()

        facts = {}

        # Remove common explicit memory prefixes.
        cleaned = re.sub(
            r"^(remember|remeber|rember)"
            r"(?:\s+that)?\s+",
            "",
            original,
            flags=re.IGNORECASE,
        ).strip()

        cleaned_lower = cleaned.lower()

        # "I am learning Python for AI development."
        match = re.search(
            r"^i\s+(?:am|'m)\s+learning\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match:
            value = match.group(1).strip()
            if value:
                facts["learning"] = value

        # "I am studying Python."
        if not facts:
            match = re.search(
                r"^i\s+(?:am|'m)\s+studying\s+(.+?)\s*[.!?]*$",
                cleaned,
                re.IGNORECASE,
            )

            if match and match.group(1).strip():
                facts["learning"] = match.group(1).strip()

        # "I use Python."
        match = re.search(
            r"^i\s+(?:am\s+)?using\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match and match.group(1).strip():
            value = match.group(1).strip()

            if re.search(r"\b(python|javascript|java|c\+\+|c#)\b", value, re.I):
                facts["programming_language"] = value

        match = re.search(
            r"^i\s+use\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match and match.group(1).strip():
            value = match.group(1).strip()

            if re.search(r"\b(python|javascript|java|c\+\+|c#)\b", value, re.I):
                facts["programming_language"] = value

        # "My project is called Personal AI Assistant."
        match = re.search(
            r"^my\s+project\s+is\s+called\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match and match.group(1).strip():
            facts["project_name"] = match.group(1).strip()

        # "My favorite color is blue."
        match = re.search(
            r"^my\s+favou?rite\s+([a-zA-Z _-]+?)"
            r"\s+is\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match:
            topic = match.group(1).strip().lower()
            value = match.group(2).strip()

            if topic and value:
                facts[f"favorite_{topic.replace(' ', '_')}"] = value

        # "My programming language is Python."
        match = re.search(
            r"^my\s+programming\s+language\s+is\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match and match.group(1).strip():
            facts["programming_language"] = match.group(1).strip()

        # "My goal is to build an AI assistant."
        match = re.search(
            r"^my\s+goal\s+is\s+(.+?)\s*[.!?]*$",
            cleaned,
            re.IGNORECASE,
        )

        if match and match.group(1).strip():
            facts["goals"] = match.group(1).strip()

        return facts

    # ========================================================
    # EXTRACT AND SAVE FACTS
    # ========================================================

    def extract_and_save_facts(self, text):
        """
        Extract facts using simple rules first.
        Use Ollama only for explicit memory statements that
        cannot be handled by the simple extractor.
        """

        original = self._clean_user_message(text).strip()

        if not original:
            return []

        if not self._looks_like_personal_fact(original):
            return []

        simple_facts = self._extract_simple_facts(original)

        # Deterministic facts are more reliable than small-model guesses.
        for key, value in simple_facts.items():
            if self._valid_fact(key, value):
                self.save_fact(key, value)

        # If simple extraction found facts, don't let Ollama overwrite them.
        if simple_facts:
            return list(simple_facts.items())

        # Do not ask a small model to interpret every ordinary statement.
        if not re.match(
            r"^(remember|remeber|rember)\b",
            original,
            re.IGNORECASE,
        ):
            return []

        existing_keys = self._get_existing_fact_keys()

        prompt = f"""
Extract only personal facts explicitly stated by the user.

Existing fact keys:
{json.dumps(existing_keys, ensure_ascii=False)}

User message:
{original}

Rules:
- Never invent information.
- Never use the user's question as a fact value.
- Extract only facts about the user.
- Use short lowercase snake_case keys.
- Keep the value close to the user's actual wording.
- If no reliable fact can be extracted, return an empty facts list.
- Return only JSON in this format:
{{"facts": [{{"key": "learning", "value": "Python"}}]}}
"""

        try:
            response = requests.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "Extract personal facts accurately. "
                                "Never invent facts. Return valid JSON only."
                            ),
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    "format": "json",
                    "stream": False,
                    "think": False,
                    "options": {
                        "temperature": 0,
                        "num_predict": 200,
                    },
                },
                timeout=120,
            )

            response.raise_for_status()

            content = response.json()["message"]["content"]
            extracted = json.loads(content)
            facts = extracted.get("facts", [])

            saved_facts = []

            if not isinstance(facts, list):
                return saved_facts

            for fact in facts:
                if not isinstance(fact, dict):
                    continue

                key = fact.get("key")
                value = fact.get("value")

                if not isinstance(key, str):
                    continue

                if not isinstance(value, str):
                    continue

                key = self._normalize_fact_key(key)
                value = value.strip()

                if not self._valid_fact(key, value):
                    continue

                self.save_fact(key, value)
                saved_facts.append((key, value))

            return saved_facts

        except (
            requests.RequestException,
            KeyError,
            TypeError,
            ValueError,
            json.JSONDecodeError,
        ) as error:
            print(f"[Memory extraction warning] {error}")
            return []

    def _valid_fact(self, key, value):
        """Reject empty values, question-like values, and placeholders."""

        key = self._normalize_fact_key(key)
        value = str(value).strip()

        if not key or not value or len(key) > 255:
            return False

        lowered_value = value.lower().strip(" .!?")

        invalid_values = {
            "",
            "unknown",
            "none",
            "null",
            "n/a",
            "not specified",
            "not known",
            "learning",
            "what am i learning",
            "what do i learn",
            "what am i studying",
        }

        if lowered_value in invalid_values:
            return False

        if self._looks_like_question(value):
            return False

        # A fact value should not simply repeat the question topic.
        if key in {"learning", "learning_topic", "what_i_am_learning"}:
            if lowered_value in {"what am i learning", "learning"}:
                return False

        return True

    def _get_existing_fact_keys(self):
        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT fact_key
                FROM assistant_memory_facts
            """)

            return [row[0] for row in cursor.fetchall()]

        finally:
            cursor.close()
            connection.close()

    
    # ========================================================
    # SAVE, UPDATE, DELETE, AND SEARCH FACTS
    # ========================================================

    def save_fact(self, key, value):
        """Save a fact or overwrite its existing value."""
        key = self._normalize_fact_key(key)
        value = str(value).strip()

        if not self._valid_fact(key, value):
            return False

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO assistant_memory_facts
                    (fact_key, fact_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    fact_value = VALUES(fact_value)
            """, (key, value))

            connection.commit()
            return True

        finally:
            cursor.close()
            connection.close()

    def update_fact(self, key, value):
        """Update a fact or create it if it doesn't exist."""
        return self.save_fact(key, value)

    def delete_fact(self, key):
        """Delete a saved fact, including legacy key formats."""
        key = self._normalize_fact_key(key)

        aliases = {
            "favorite_color": [
                "favorite_color",
                "favourite_color",
                "favorite color",
                "favourite color",
            ],
            "favorite_food": [
                "favorite_food",
                "favourite_food",
                "favorite food",
                "favourite food",
            ],
        }

        keys_to_delete = aliases.get(key, [key])

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            placeholders = ", ".join(
                ["%s"] * len(keys_to_delete)
            )

            cursor.execute(
                f"""
                DELETE FROM assistant_memory_facts
                WHERE fact_key IN ({placeholders})
                """,
                tuple(keys_to_delete),
            )

            connection.commit()
            return cursor.rowcount > 0

        finally:
            cursor.close()
            connection.close()

    def get_fact(self, key):
        """Get one saved fact by its key."""
        key = self._normalize_fact_key(key)

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT fact_value
                FROM assistant_memory_facts
                WHERE fact_key = %s
                LIMIT 1
            """, (key,))

            row = cursor.fetchone()
            return row[0] if row else None

        finally:
            cursor.close()
            connection.close()

    def search_saved_facts(self, query=None):
        """Return all facts or search by key/value."""
        connection = self.get_connection()
        cursor = connection.cursor(dictionary=True)

        try:
            if query is None or not str(query).strip():
                cursor.execute("""
                    SELECT fact_key, fact_value
                    FROM assistant_memory_facts
                    ORDER BY fact_key
                """)
            else:
                term = "%" + str(query).strip() + "%"

                cursor.execute("""
                    SELECT fact_key, fact_value
                    FROM assistant_memory_facts
                    WHERE fact_key LIKE %s
                       OR fact_value LIKE %s
                    ORDER BY fact_key
                """, (term, term))

            return cursor.fetchall()

        finally:
            cursor.close()
            connection.close()

    def get_saved_facts_text(self, query=None):
        """Return saved facts as readable text."""
        facts = self.search_saved_facts(query)

        if not facts:
            return "I don't have any saved facts matching that request."

        return "\n".join(
            f'{fact["fact_key"]}: {fact["fact_value"]}'
            for fact in facts
        )

    # ========================================================
    # FIRST USER REQUEST
    # ========================================================

    def get_first_user_request(self):
        first_request = self.load_state("first_user_request")

        if first_request:
            return self._clean_user_message(first_request)

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT content
                FROM assistant_memory_messages
                WHERE role = 'user'
                ORDER BY id ASC
                LIMIT 1
            """)

            row = cursor.fetchone()

            if row:
                first_request = self._clean_user_message(row[0])
                self.save_state("first_user_request", first_request)
                return first_request

            return None

        finally:
            cursor.close()
            connection.close()

    # ========================================================
    # CONVERSATION HISTORY
    # ========================================================

    def get_recent_conversation(self, limit=10):
        try:
            limit = max(1, int(limit))
        except (ValueError, TypeError):
            limit = 10

        messages = self.history[-limit:]

        if not messages:
            return "There is no recent conversation."

        return "\n".join(
            f'{message["role"].capitalize()}: {message["content"]}'
            for message in messages
        )

    def get_summary(self):
        return self.summary or "No conversation summary is available yet."

    def get_full_memory(self):
        return (
            "Conversation summary:\n"
            + self.get_summary()
            + "\n\nRecent conversation:\n"
            + self.get_recent_conversation()
            + "\n\nSaved facts:\n"
            + self.get_saved_facts_text()
        )

    # ========================================================
    # REQUEST AND INTENT MEMORY
    # ========================================================

    def remember_request(self, request):
        self.last_request = str(request)
        self.save_state("last_request", self.last_request)

    def remember_intent(self, intent):
        self.last_intent = str(intent)
        self.save_state("last_intent", self.last_intent)

    # ========================================================
    # FOLLOW-UP QUESTIONS
    # ========================================================

    def ask_for(self, information):
        self.waiting_for = str(information)
        self.save_state("waiting_for", self.waiting_for)

        return f"Please provide {self.waiting_for}."

    def clear_waiting(self):
        self.waiting_for = None
        self.save_state("waiting_for", "")

    # ========================================================
    # CONTEXT MEMORY
    # ========================================================

    def set_context(self, key, value):
        key = str(key).strip()

        if not key:
            return False

        if value is None:
            stored_value = ""
        elif isinstance(value, str):
            stored_value = value
        else:
            stored_value = json.dumps(
                value,
                ensure_ascii=False,
            )

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO assistant_memory_context
                    (context_key, context_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    context_value = VALUES(context_value)
            """, (key, stored_value))

            connection.commit()
            self.context[key] = stored_value
            return True

        finally:
            cursor.close()
            connection.close()

    def get_context(self, key, default=None):
        return self.context.get(key, default)

    # ========================================================
    # CUSTOMER MEMORY
    # ========================================================

    def remember_customer(self, customer_key, customer_data):
        customer_key = str(customer_key).strip()

        if not customer_key:
            return False

        if isinstance(customer_data, str):
            stored_data = customer_data

            try:
                cached_data = json.loads(customer_data)
            except (json.JSONDecodeError, TypeError):
                cached_data = customer_data

        else:
            stored_data = json.dumps(
                customer_data,
                ensure_ascii=False,
            )
            cached_data = customer_data

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                INSERT INTO assistant_memory_customers
                    (customer_key, customer_data)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE
                    customer_data = VALUES(customer_data)
            """, (customer_key, stored_data))

            connection.commit()
            self.customers[customer_key] = cached_data
            return True

        finally:
            cursor.close()
            connection.close()

    def get_customer(self, customer_key=None):
        if not customer_key:
            return None

        customer_key = str(customer_key).strip()

        if customer_key in self.customers:
            return self.customers[customer_key]

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("""
                SELECT customer_data
                FROM assistant_memory_customers
                WHERE customer_key = %s
            """, (customer_key,))

            row = cursor.fetchone()

            if not row:
                return None

            try:
                data = json.loads(row[0])
            except (json.JSONDecodeError, TypeError):
                data = row[0]

            self.customers[customer_key] = data
            return data

        finally:
            cursor.close()
            connection.close()

    # ========================================================
    # CLEAR MEMORY
    # ========================================================

    def clear(self):
        """
        Clear conversation history, summary, and temporary context.
        Saved personal facts are deliberately preserved.
        """

        connection = self.get_connection()
        cursor = connection.cursor()

        try:
            cursor.execute("DELETE FROM assistant_memory_messages")
            cursor.execute("DELETE FROM assistant_memory_state")
            cursor.execute("DELETE FROM assistant_memory_context")
            cursor.execute("DELETE FROM assistant_memory_customers")

            connection.commit()

        finally:
            cursor.close()
            connection.close()

        self.history = []
        self.summary = ""
        self.last_intent = None
        self.last_request = None
        self.waiting_for = None
        self.context = {}
        self.customers = {}