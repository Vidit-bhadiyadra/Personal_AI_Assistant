import re
import mysql.connector
from langchain_core.tools import tool


# ============================================================
# DATABASE CONFIGURATION
# ============================================================

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "",
    "database": "personal_ai_assistant"
}


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


# ============================================================
# CUSTOMER HELPERS
# ============================================================

def clean_name(name):
    name = name.strip()
    name = re.sub(r"^[?.!,]+|[?.!,]+$", "", name)
    name = re.sub(r"'s$", "", name, flags=re.IGNORECASE)
    return name.strip()


def get_customer_id(name):
    name = clean_name(name)
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT id
            FROM customers
            WHERE LOWER(name) = LOWER(%s)
            LIMIT 1
            """,
            (name,)
        )
        result = cursor.fetchone()
        return result[0] if result else None

    finally:
        cursor.close()
        connection.close()



def extract_customer_name(request):
    text = request.strip()

    customer_prefix = r"(?:the\s+)?(?:customer\s+)?"

    patterns = [
        r"\b(?:generate|create|prepare|show|get)\s+"
        r"(?:a\s+)?(?:complete\s+)?(?:customer\s+)?"
        r"(?:summary\s+)?report\s+for\s+(?:customer\s+)?([a-zA-Z]+)\b",

        r"\bfind\s+customer\s+id\s+for\s+customer\s+([a-zA-Z]+)\b",

        r"\b(?:find|search\s+for|lookup|look\s+up)\s+"
        r"(?:the\s+)?customer\s+"
        r"(?!details\b|information\b|profile\b|record\b|data\b)"
        r"([a-zA-Z]+)\b",

        r"\b([a-zA-Z]+)'s\s+(?:latest|last|recent)\s+order\b",
        rf"\b(?:latest|last|recent)\s+order\s+(?:for|of)\s+{customer_prefix}([a-zA-Z]+)\b",
        rf"\b(?:orders|order\s+history|purchase\s+history)\s+(?:for|of)\s+{customer_prefix}([a-zA-Z]+)\b",
        r"\bshow\s+me\s+([a-zA-Z]+)'s\s+orders\b",
        r"\bshow\s+([a-zA-Z]+)'s\s+orders\b",
        rf"\b(?:total\s+purchase\s+amount|total\s+purchases?|total\s+amount)\s+(?:for|of)\s+{customer_prefix}([a-zA-Z]+)\b",
        r"\bhow\s+much\s+has\s+([a-zA-Z]+)\s+purchased\b",
        r"\bhow\s+much\s+did\s+([a-zA-Z]+)\s+purchase\b",
        r"\bwhat\s+did\s+([a-zA-Z]+)\s+buy\b",
        r"\bwhat\s+has\s+([a-zA-Z]+)\s+(?:buy|bought|purchase|purchased)\b",
        r"\b([a-zA-Z]+)'s\s+(?:email|phone|city|details|information)\b",
        rf"\b(?:for|of)\s+{customer_prefix}([a-zA-Z]+)\s*[?.!,]*$",

        r"\b(?:find|search\s+for|lookup|look\s+up)\s+"
        r"(?!customer\s+(?:detail|details|information|profile|record|records|data|order|orders|history|purchase|purchases)\b)"
        r"([a-zA-Z]+)\b",
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = clean_name(match.group(1))

            # Do not interpret generic descriptions as customer names.
            if name.lower() in {
                "detail", "details",
                "information",
                "profile",
                "record", "records",
                "data",
                "order", "orders",
                "history", "purchase", "purchases",
                "customer"
            }:
                continue

            return name

    return None

# ============================================================
# CUSTOMER OPERATIONS
# ============================================================

def add_customer(name, email, city):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO customers (name, email, city)
            VALUES (%s, %s, %s)
            """,
            (name, email, city)
        )

        connection.commit()
        customer_id = cursor.lastrowid

        return (
            "Customer added successfully.\n"
            f"Customer ID: {customer_id}\n"
            f"Name: {name}\n"
            f"Email: {email}\n"
            f"City: {city}"
        )

    finally:
        cursor.close()
        connection.close()


def find_customer(name, field=None):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, name, email, city
            FROM customers
            WHERE LOWER(name) = LOWER(%s)
            LIMIT 1
            """,
            (name,)
        )

        customer = cursor.fetchone()

        if not customer:
            return f"No customer found with name: {name}"

        if field:
            value = customer.get(field)

            if value is None or value == "":
                return (
                    f"{field.capitalize()} is not available "
                    f"for {customer['name']}."
                )

            if field == "id":
                return f"Customer ID: {value}"

            return f"{customer['name']}'s {field} is {value}."

        return (
            f"ID: {customer['id']}\n"
            f"Name: {customer['name']}\n"
            f"Email: {customer['email']}\n"
            f"City: {customer['city']}"
        )

    finally:
        cursor.close()
        connection.close()


def update_customer(customer_id, name, email, city):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE customers
            SET name = %s,
                email = %s,
                city = %s
            WHERE id = %s
            """,
            (name, email, city, customer_id)
        )

        connection.commit()
        rows_updated = cursor.rowcount

        if rows_updated == 0:
            return "Customer not found."

        return "Customer updated successfully."

    finally:
        cursor.close()
        connection.close()


def delete_customer(customer_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM customers WHERE id = %s",
            (customer_id,)
        )

        connection.commit()

        if cursor.rowcount == 0:
            return "Customer not found."

        return "Customer deleted successfully."

    finally:
        cursor.close()
        connection.close()


# ============================================================
# ORDER OPERATIONS
# ============================================================

def find_orders(customer_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, product, amount, order_date
            FROM orders
            WHERE customer_id = %s
            ORDER BY order_date DESC, id DESC
            """,
            (customer_id,)
        )
        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def find_latest_order(customer_id):
    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT id, product, amount, order_date
            FROM orders
            WHERE customer_id = %s
            ORDER BY order_date DESC, id DESC
            LIMIT 1
            """,
            (customer_id,)
        )
        return cursor.fetchone()

    finally:
        cursor.close()
        connection.close()


def get_total_purchase(customer_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            SELECT COALESCE(SUM(amount), 0)
            FROM orders
            WHERE customer_id = %s
            """,
            (customer_id,)
        )
        return cursor.fetchone()[0]

    finally:
        cursor.close()
        connection.close()

# ============================================================
# ALL CUSTOMERS ORDER SUMMARY
# ============================================================

def get_all_customer_order_summary():

    connection = get_connection()
    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                c.id,
                c.name,
                c.email,
                c.city,
                COUNT(o.id) AS order_count,
                COALESCE(SUM(o.amount), 0) AS total_purchase,
                COALESCE(AVG(o.amount), 0) AS average_order_value

            FROM customers c

            LEFT JOIN orders o
                ON c.id = o.customer_id

            GROUP BY
                c.id,
                c.name,
                c.email,
                c.city

            ORDER BY c.name
        """)

        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()

def add_order(customer_id, product, amount, order_date):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO orders
                (customer_id, product, amount, order_date)
            VALUES (%s, %s, %s, %s)
            """,
            (customer_id, product, amount, order_date)
        )

        connection.commit()
        order_id = cursor.lastrowid

        return f"Order added successfully.\nOrder ID: {order_id}"

    finally:
        cursor.close()
        connection.close()


def update_order(order_id, product, amount, order_date):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            """
            UPDATE orders
            SET product = %s,
                amount = %s,
                order_date = %s
            WHERE id = %s
            """,
            (product, amount, order_date, order_id)
        )

        connection.commit()

        if cursor.rowcount == 0:
            return "Order not found."

        return "Order updated successfully."

    finally:
        cursor.close()
        connection.close()


def delete_order(order_id):
    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "DELETE FROM orders WHERE id = %s",
            (order_id,)
        )

        connection.commit()

        if cursor.rowcount == 0:
            return "Order not found."

        return "Order deleted successfully."

    finally:
        cursor.close()
        connection.close()


# ============================================================
# MAIN DATABASE TOOL
# ============================================================

@tool
def database(request: str) -> str:
    """
    Handle customer and order database operations.

    Supports customer lookup, customer updates, customer deletion,
    order history, latest orders, and total purchase amounts.
    """

    try:
        text = request.strip()
        lower_text = text.lower()

        # ----------------------------------------------------
        # ALL CUSTOMERS ORDER SUMMARY REPORT
        # ----------------------------------------------------

        report_keywords = [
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
            "orders summary for all customers"
        ]

        if any(keyword in lower_text for keyword in report_keywords):

            customers = get_all_customer_order_summary()

            if not customers:
                return "No customers found in the database."

            total_customers = len(customers)
            total_orders = 0
            grand_total = 0

            output = [
                "========================================",
                "       ALL CUSTOMERS ORDER REPORT",
                "========================================"
            ]

            for customer in customers:

                order_count = int(customer["order_count"])
                total_purchase = float(customer["total_purchase"])
                average_order = float(customer["average_order_value"])

                total_orders += order_count
                grand_total += total_purchase

                output.append("")
                output.append("----------------------------------------")
                output.append(f"Customer ID: {customer['id']}")
                output.append(f"Name: {customer['name']}")
                output.append(f"Email: {customer['email']}")
                output.append(f"City: {customer['city']}")
                output.append(f"Number of Orders: {order_count}")
                output.append(
                    f"Total Purchase: ₹{total_purchase:,.2f}"
                )
                output.append(
                    f"Average Order Value: ₹{average_order:,.2f}"
                )

            output.extend([
                "",
                "========================================",
                "             OVERALL SUMMARY",
                "========================================",
                f"Total Customers: {total_customers}",
                f"Total Orders: {total_orders}",
                f"Total Sales: ₹{grand_total:,.2f}",
                "========================================"
            ])

            return "\n".join(output)

        # ----------------------------------------------------
        # UPDATE CUSTOMER
        # Examples:
        # update vidit's city to Ahmedabad
        # change vidit's email to vidit@example.com
        # update vidit's name to Vidit Patel
        # ----------------------------------------------------

        update_match = re.search(
            r"\b(?:update|change|modify|edit|set)\s+"
            r"(.+?)'s\s+(city|email|name)\s+to\s+(.+?)\s*[?.!]*$",
            text,
            re.IGNORECASE
        )

        if update_match:
            customer_name = clean_name(update_match.group(1))
            field = update_match.group(2).lower()
            new_value = update_match.group(3).strip().rstrip(".,!?")

            if not new_value:
                return f"Please provide the new {field}."

            connection = get_connection()
            cursor = connection.cursor(dictionary=True)

            try:
                cursor.execute(
                    """
                    SELECT id, name, email, city
                    FROM customers
                    WHERE LOWER(name) = LOWER(%s)
                    LIMIT 1
                    """,
                    (customer_name,)
                )
                customer = cursor.fetchone()

            finally:
                cursor.close()
                connection.close()

            if not customer:
                return f"No customer found with name: {customer_name}"

            # Preserve all existing values except the field being updated.
            name = customer["name"]
            email = customer["email"]
            city = customer["city"]

            if field == "name":
                name = new_value
            elif field == "email":
                email = new_value
            elif field == "city":
                city = new_value

            return update_customer(
                customer["id"],
                name,
                email,
                city
            )

        # ----------------------------------------------------
        # DETECT CUSTOMER FIELD
        # ----------------------------------------------------

        requested_field = None

        if re.search(r"\b(e-?mail)\b", lower_text):
            requested_field = "email"
        elif re.search(r"\b(city|town)\b", lower_text):
            requested_field = "city"
        elif re.search(
            r"\b(phone|mobile|telephone|contact number)\b",
            lower_text
        ):
            requested_field = "phone"
        elif re.search(r"\bname\b", lower_text):
            requested_field = "name"
        elif re.search(r"\bcustomer\s+id\b|\bid\b", lower_text):
            requested_field = "id"

        # ----------------------------------------------------
        # ADD CUSTOMER
        # ----------------------------------------------------

        if (
            "add customer" in lower_text
            or "create customer" in lower_text
            or "new customer" in lower_text
        ):
            return (
                "To add a customer, provide:\n"
                "name, email, and city."
            )

        # ----------------------------------------------------
        # DELETE CUSTOMER
        # ----------------------------------------------------

        if "delete customer" in lower_text:
            return "To delete a customer, provide the customer ID."

        # ----------------------------------------------------
        # ADD ORDER
        # ----------------------------------------------------

        if (
            "add order" in lower_text
            or "create order" in lower_text
            or "new order" in lower_text
        ):
            return (
                "To add an order, provide:\n"
                "customer ID, product, amount, and order date."
            )

        # ----------------------------------------------------
        # UPDATE ORDER
        # ----------------------------------------------------

        if "update order" in lower_text:
            return (
                "To update an order, provide:\n"
                "order ID, product, amount, and order date."
            )

        # ----------------------------------------------------
        # DELETE ORDER
        # ----------------------------------------------------

        if "delete order" in lower_text:
            return "To delete an order, provide the order ID."

        # ----------------------------------------------------
        # EXTRACT CUSTOMER NAME
        # ----------------------------------------------------

        customer_name = extract_customer_name(text)

        
        # ----------------------------------------------------
        # CUSTOMER SUMMARY REPORT
        # ----------------------------------------------------

        if any(phrase in lower_text for phrase in [
            "customer report",
            "summary report",
            "complete report",
            "customer summary",
            "full report",
            "generate report",
            "create report",
        ]):

            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            # Retrieve customer details.
            customer_details = find_customer(customer_name)

            if customer_details.startswith("No customer found"):
                return customer_details

            # Retrieve customer ID.
            customer_id = get_customer_id(customer_name)

            if customer_id is None:
                return f"No customer found with name: {customer_name}"

            # Retrieve all customer orders.
            orders = find_orders(customer_id)

            # Calculate order statistics.
            order_count = len(orders)

            total_value = sum(
                float(order["amount"]) for order in orders
            )

            average_value = (
                total_value / order_count
                if order_count > 0 else 0
            )

            # Find most expensive and latest orders.
            most_expensive_order = (
                max(orders, key=lambda order: float(order["amount"]))
                if orders else None
            )

            latest_order = orders[0] if orders else None

            # Build customer report.
            report = [
                "========================================",
                f"CUSTOMER SUMMARY REPORT: {customer_name}",
                "========================================",
                "",
                "CUSTOMER DETAILS",
                "----------------------------------------",
                customer_details,
                "",
                "ORDER ANALYTICS",
                "----------------------------------------",
                f"Total number of orders: {order_count}",
                f"Total order value: ₹{total_value:,.2f}",
                f"Average order value: ₹{average_value:,.2f}",
            ]

            if most_expensive_order:
                report.extend([
                    "",
                    "MOST EXPENSIVE ORDER",
                    "----------------------------------------",
                    f"Order ID: {most_expensive_order['id']}",
                    f"Product: {most_expensive_order['product']}",
                    f"Amount: ₹{float(most_expensive_order['amount']):,.2f}",
                    f"Date: {most_expensive_order['order_date']}",
                ])
            else:
                report.extend([
                    "",
                    "No orders found for this customer."
                ])

            if latest_order:
                report.extend([
                    "",
                    "LATEST ORDER",
                    "----------------------------------------",
                    f"Order ID: {latest_order['id']}",
                    f"Product: {latest_order['product']}",
                    f"Amount: ₹{float(latest_order['amount']):,.2f}",
                    f"Date: {latest_order['order_date']}",
                ])

            report.extend([
                "",
                "COMPLETE ORDER HISTORY",
                "----------------------------------------",
            ])

            for order in orders:
                report.append(
                    f"Order ID: {order['id']} | "
                    f"Product: {order['product']} | "
                    f"Amount: ₹{float(order['amount']):,.2f} | "
                    f"Date: {order['order_date']}"
                )

            report.extend([
                "",
                "========================================",
                "END OF CUSTOMER REPORT",
                "========================================",
            ])

            return "\n".join(report)


        # ----------------------------------------------------
        # TOTAL PURCHASE
        # ----------------------------------------------------

        if any(phrase in lower_text for phrase in [
            "total purchase",
            "total purchases",
            "total purchase amount",
            "how much has",
            "how much did"
        ]):
            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            customer_id = get_customer_id(customer_name)

            if customer_id is None:
                return f"No customer found with name: {customer_name}"

            total = get_total_purchase(customer_id)

            return (
                f"Total purchase amount for "
                f"{customer_name}: ₹{total}"
            )

        # ----------------------------------------------------
        # LATEST ORDER
        # ----------------------------------------------------

        if any(phrase in lower_text for phrase in [
            "latest order",
            "last order",
            "recent order"
        ]):
            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            customer_id = get_customer_id(customer_name)

            if customer_id is None:
                return f"No customer found with name: {customer_name}"

            order = find_latest_order(customer_id)

            if order is None:
                return f"No orders found for {customer_name}."

            return (
                f"Latest order for {customer_name}:\n"
                f"Order ID: {order['id']}\n"
                f"Product: {order['product']}\n"
                f"Amount: ₹{order['amount']}\n"
                f"Date: {order['order_date']}"
            )

        # ----------------------------------------------------
        # ALL ORDERS / ORDER HISTORY
        # ----------------------------------------------------

        if (
            ("show me" in lower_text and "orders" in lower_text)
            or "order history" in lower_text
            or "purchase history" in lower_text
            or "customer orders" in lower_text
            or "orders for" in lower_text
            or "orders of" in lower_text
        ):
            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            customer_id = get_customer_id(customer_name)

            if customer_id is None:
                return f"No customer found with name: {customer_name}"

            orders = find_orders(customer_id)

            if not orders:
                return f"No orders found for {customer_name}."

            output = [f"Orders for {customer_name}:"]

            for order in orders:
                output.append(
                    f"Order ID: {order['id']} | "
                    f"Product: {order['product']} | "
                    f"Amount: ₹{order['amount']} | "
                    f"Date: {order['order_date']}"
                )

            return "\n".join(output)

        # ----------------------------------------------------
        # WHAT DID CUSTOMER BUY?
        # ----------------------------------------------------

        if (
            ("what did" in lower_text or "what has" in lower_text)
            and any(word in lower_text for word in [
                "buy", "bought", "purchase", "purchased"
            ])
        ):
            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            customer_id = get_customer_id(customer_name)

            if customer_id is None:
                return f"No customer found with name: {customer_name}"

            orders = find_orders(customer_id)

            if not orders:
                return f"No purchases found for {customer_name}."

            output = [f"Purchases made by {customer_name}:"]

            for order in orders:
                output.append(
                    f"- {order['product']} "
                    f"(₹{order['amount']}) "
                    f"on {order['order_date']}"
                )

            return "\n".join(output)

        # ----------------------------------------------------
        # CUSTOMER DETAILS / EMAIL / CITY / FIND
        # ----------------------------------------------------

        if (
            "customer" in lower_text
            or "email" in lower_text
            or "e-mail" in lower_text
            or "phone" in lower_text
            or "mobile" in lower_text
            or "city" in lower_text
            or "town" in lower_text
            or "name" in lower_text
            or lower_text.startswith("find ")
            or lower_text.startswith("search ")
            or lower_text.startswith("lookup ")
        ):
            if not customer_name:
                return (
                    "__NEEDS_CUSTOMER_NAME__\n"
                    "Please provide the customer name."
                )

            print(f"[Database request received: {text}]")
            print(f"[Database field selected: {requested_field}]")

            return find_customer(customer_name, requested_field)

        # ----------------------------------------------------
        # DEFAULT
        # ----------------------------------------------------

        return (
            "I understood that you want to use the database, "
            "but I could not determine the database operation."
        )

    except Exception as e:
        return f"Database error: {str(e)}"