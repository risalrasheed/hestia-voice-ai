import random


async def get_weather(city: str) -> str:
    return random.choice(["Sunny", "Rainy", "Windy", "Cloudy", "Stormy", "Snowy"])
