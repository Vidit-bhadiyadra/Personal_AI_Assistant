from tools.database import (
    add_customer,
    find_customer,
    update_customer,
    delete_customer,
    add_order,
    find_order,
    update_order,
    delete_order
)


def customer_menu():

    while True:

        print("\n")
        print("=" * 50)
        print("CUSTOMER MANAGEMENT")
        print("=" * 50)

        print("1. Add Customer")
        print("2. Find Customer")
        print("3. Update Customer")
        print("4. Delete Customer")
        print("5. Back")

        choice = input("\nEnter choice: ")

        # ----------------------------------
        # ADD CUSTOMER
        # ----------------------------------

        if choice == "1":

            print("\n--- Add Customer ---")

            name = input("Name: ")
            email = input("Email: ")
            city = input("City: ")

            result = add_customer.invoke({
                "name": name,
                "email": email,
                "city": city
            })

            print("\n" + result)

        # ----------------------------------
        # FIND CUSTOMER
        # ----------------------------------

        elif choice == "2":

            print("\n--- Find Customer ---")

            name = input(
                "Enter customer name: "
            )

            result = find_customer.invoke({
                "name": name
            })

            print("\n" + result)

        # ----------------------------------
        # UPDATE CUSTOMER
        # ----------------------------------

        elif choice == "3":

            print("\n--- Update Customer ---")

            customer_id = int(
                input("Customer ID: ")
            )

            name = input("New name: ")
            email = input("New email: ")
            city = input("New city: ")

            result = update_customer.invoke({
                "customer_id": customer_id,
                "name": name,
                "email": email,
                "city": city
            })

            print("\n" + result)

        # ----------------------------------
        # DELETE CUSTOMER
        # ----------------------------------

        elif choice == "4":

            print("\n--- Delete Customer ---")

            customer_id = int(
                input("Customer ID: ")
            )

            confirmation = input(
                "Are you sure? (yes/no): "
            )

            if confirmation.lower() == "yes":

                result = delete_customer.invoke({
                    "customer_id": customer_id
                })

                print("\n" + result)

            else:

                print("\nDelete cancelled.")

        elif choice == "5":

            break

        else:

            print("\nInvalid choice.")


def order_menu():

    while True:

        print("\n")
        print("=" * 50)
        print("ORDER MANAGEMENT")
        print("=" * 50)

        print("1. Add Order")
        print("2. Find Orders")
        print("3. Update Order")
        print("4. Delete Order")
        print("5. Back")

        choice = input("\nEnter choice: ")

        # ----------------------------------
        # ADD ORDER
        # ----------------------------------

        if choice == "1":

            print("\n--- Add Order ---")

            customer_id = int(
                input("Customer ID: ")
            )

            product = input(
                "Product: "
            )

            amount = float(
                input("Amount: ")
            )

            order_date = input(
                "Order date (YYYY-MM-DD): "
            )

            result = add_order.invoke({
                "customer_id": customer_id,
                "product": product,
                "amount": amount,
                "order_date": order_date
            })

            print("\n" + result)

        # ----------------------------------
        # FIND ORDERS
        # ----------------------------------

        elif choice == "2":

            print("\n--- Find Orders ---")

            customer_id = int(
                input("Customer ID: ")
            )

            result = find_order.invoke({
                "customer_id": customer_id
            })

            print("\n" + result)

        # ----------------------------------
        # UPDATE ORDER
        # ----------------------------------

        elif choice == "3":

            print("\n--- Update Order ---")

            order_id = int(
                input("Order ID: ")
            )

            product = input(
                "New product: "
            )

            amount = float(
                input("New amount: ")
            )

            order_date = input(
                "New order date (YYYY-MM-DD): "
            )

            result = update_order.invoke({
                "order_id": order_id,
                "product": product,
                "amount": amount,
                "order_date": order_date
            })

            print("\n" + result)

        # ----------------------------------
        # DELETE ORDER
        # ----------------------------------

        elif choice == "4":

            print("\n--- Delete Order ---")

            order_id = int(
                input("Order ID: ")
            )

            confirmation = input(
                "Are you sure? (yes/no): "
            )

            if confirmation.lower() == "yes":

                result = delete_order.invoke({
                    "order_id": order_id
                })

                print("\n" + result)

            else:

                print("\nDelete cancelled.")

        elif choice == "5":

            break

        else:

            print("\nInvalid choice.")


def main():

    while True:

        print("\n")
        print("=" * 50)
        print("PERSONAL AI ASSISTANT - DATABASE")
        print("=" * 50)

        print("1. Customer Management")
        print("2. Order Management")
        print("3. Exit")

        choice = input("\nEnter choice: ")

        if choice == "1":

            customer_menu()

        elif choice == "2":

            order_menu()

        elif choice == "3":

            print("\nExiting database management...")

            break

        else:

            print("\nInvalid choice.")


if __name__ == "__main__":
    main()