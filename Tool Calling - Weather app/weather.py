# Read environment variables and parse JSON tool arguments.
import os
import json

# Print the final result in a readable format.
from pprint import pprint

# Send prompts to Groq and make HTTP requests to the weather API.
from groq import Groq
import requests
from dotenv import load_dotenv

# Load API keys from the project's .env file.
load_dotenv()


# Fetch the current weather for one city from OpenWeatherMap.
def get_weather(city):
	# Read the weather service key; the request cannot work without it.
	api_key = os.getenv("WEATHER_API_KEY")
	if not api_key:
		raise RuntimeError("Add WEATHER_API_KEY to your .env file.")

	# Pass the city, API key, and Celsius units as query parameters.
	response = requests.get(
		"https://api.openweathermap.org/data/2.5/weather",
		params={"q": city, "appid": api_key, "units": "metric"},
		timeout=15,   # Set a timeout to avoid hanging indefinitely on slow responses.
	)
	# Raise an error for HTTP failures, such as an invalid key or city.
	response.raise_for_status()
	# Convert the API's JSON response into a Python dictionary.
	return response.json()


# Describe the Python function so Groq knows when and how to call it.
tools = [{
	"type": "function",
	"function": {
		# This name must match the Python function called below.
		"name": "get_weather",
		"description": "Get the current weather for a city.",
		# Tell the model what input the function accepts.
		"parameters": {
			"type": "object",
			"properties": {
				"city": {
					"type": "string",
					"description": "The city name, such as Mumbai or London.",
				},
			},
			# The model must provide a city when calling this tool.
			"required": ["city"],
		},
	},
}]


# Use Groq to answer a question, calling get_weather when needed.
def answer_weather_question(question):
	# Read the Groq key from the .env file.
	groq_api_key = os.getenv("GROQ_API_KEY")
	if not groq_api_key:
		raise RuntimeError("Add GROQ_API_KEY to your .env file.")

	# Create the Groq client and start the chat with the user's question.
	client = Groq(api_key=groq_api_key)
	model = "openai/gpt-oss-20b"
	# Keep messages in a list so tool results can be added to the conversation.
	messages = [{"role": "user", "content": question}]

	# Ask the model to answer or request the weather tool.
	response = client.chat.completions.create(
		model=model,
		messages=messages,
		tools=tools,
		# Let the model decide whether a weather lookup is needed.
		tool_choice="auto",
	)
	assistant_message = response.choices[0].message

	# If no tool is needed, return the model's answer directly.
	if not assistant_message.tool_calls:
		return assistant_message.content or "I couldn't answer that question."

	# Keep the model's tool-call request in the conversation history.
	messages.append(assistant_message.model_dump(exclude_none=True))
	# Run each requested tool and attach its result to the matching call.
	for tool_call in assistant_message.tool_calls:
		if tool_call.function.name == "get_weather":
			# Decode the model's city argument and fetch current weather.
			arguments = json.loads(tool_call.function.arguments)
			weather = get_weather(**arguments)
			# Send the tool result back using its matching call ID.
			messages.append({
				"role": "tool",
				"tool_call_id": tool_call.id,
				"content": json.dumps(weather),
			})

	# Ask the model to explain the weather result to the user.
	final_response = client.chat.completions.create(
		model=model,
		messages=messages,
	)
	# Return the model's final user-friendly response.
	return final_response.choices[0].message.content


# Run this prompt loop only when this file is executed directly.
if __name__ == "__main__":
	# Read a natural-language question, such as "What's the weather in Paris?"
	question = input("Ask a weather question: ").strip()
	try:
		# Print the answer returned by Groq.
		print(answer_weather_question(question))
	# Show common API, missing-key, or invalid-JSON errors clearly.
	except (requests.RequestException, RuntimeError, ValueError) as error:
		print(f"Error: {error}")

