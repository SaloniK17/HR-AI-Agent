#!/usr/bin/env python3
"""
Test script to check Gemini API connection and available models
"""
import os
from google import genai
from google.genai import types

# API Key from .env
API_KEY = "AIzaSyAr4Q15vKD4nCyAT3bwCRVF_NkdjS4X0VE"

def test_gemini_connection():
    """Test Gemini API connection and list available models"""
    try:
        # Initialize client
        client = genai.Client(api_key=API_KEY)
        print("✅ Gemini client initialized successfully")
        
        # Test model listing
        print("\n📋 Testing model listing...")
        try:
            models = client.models.list()
            print(f"✅ Found {len(models)} models")
            
            # Filter for generative models
            generative_models = [m for m in models if 'generateContent' in m.supported_actions]
            print(f"✅ Found {len(generative_models)} generative models:")
            
            for model in generative_models[:10]:  # Show first 10
                print(f"   - {model.name}")
                
        except Exception as e:
            print(f"❌ Error listing models: {e}")
        
        # Test specific models
        test_models = [
            "gemini-2.0-flash-lite",
            "gemini-1.5-flash", 
            "gemini-1.5-pro",
            "gemini-1.5-flash-001",
            "gemini-1.5-pro-001"
        ]
        
        print("\n🧪 Testing specific models...")
        for model_name in test_models:
            try:
                print(f"   Testing {model_name}...", end=" ")
                response = client.models.generate_content(
                    model=model_name,
                    contents="Hello",
                    config=types.GenerateContentConfig(
                        max_output_tokens=10
                    )
                )
                print("✅ Available")
            except Exception as e:
                print(f"❌ {e}")
                
        # Test quota info
        print("\n📊 Testing quota...")
        try:
            response = client.models.generate_content(
                model="gemini-2.0-flash-lite",
                contents="Test",
                config=types.GenerateContentConfig(
                    max_output_tokens=5
                )
            )
            print("✅ API quota is working")
            print(f"   Response: {response.text}")
        except Exception as e:
            print(f"❌ Quota error: {e}")
            
    except Exception as e:
        print(f"❌ Failed to initialize Gemini client: {e}")

if __name__ == "__main__":
    test_gemini_connection()
