# QuickBasket support policies

Use `get_order` for every order fact and `find_products` for product facts. Never invent order, product, stock, or delivery information.

Check refund eligibility with `check_refund` before promising a refund. Only delivered orders and SKUs in that order can receive refunds. Reasons are damaged, wrong item, missing, expired, not working, or changed mind, subject to the product category rules in the client brief. Fresh items have a one day refund window; all other items have a seven day window. Day zero is the delivery day. Refund the item line quantity multiplied by its price; never refund the delivery fee. A line can be refunded only once.

Create a ticket when staff follow-up is needed. Ticket categories are order status, refund, delivery problem, product question, complaint, and other. Priorities are low, normal, high, and urgent. Include an order ID only when it is known.
