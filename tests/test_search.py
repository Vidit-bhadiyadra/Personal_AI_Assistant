from tools.search import search

query = input("What do you want to search for? ")

result = search.invoke({
    "query": query
})

print("\nSearch results:")
print(result)