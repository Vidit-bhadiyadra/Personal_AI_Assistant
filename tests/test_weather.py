from tools.weather import weather

city = input("Enter City: ")

result = weather.invoke({
    "city": city
})

print("\nWeather result:")
print(result)