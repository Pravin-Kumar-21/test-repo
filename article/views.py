import requests
import os
from rest_framework.response import Response
from rest_framework import status, generics
from .models import NewsData
from .serializers import NewsDataSerializer
from openai import OpenAI


class NewsDataView(generics.ListCreateAPIView):
    queryset = NewsData.objects.all()
    serializer_class = NewsDataSerializer

    def get_client(self):
        """Return OpenAI client configured for OpenRouter"""
        return OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY"),
        )

    def scrape_with_firecrawl(self, urls):
        """Scrape articles using Firecrawl API"""
        scraped_data = []
        api_key = os.getenv("FIRECRAWL_API_KEY")
        
        if not api_key:
            return ["Firecrawl API key not configured"]
        
        headers = {
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json'
        }
        
        for url in urls:
            try:
                print(f"Scraping with Firecrawl: {url}")
                
                # Firecrawl API endpoint
                api_url = "https://api.firecrawl.dev/v1/scrape"
                
                # Prepare the request payload
                payload = {
                    "url": url,
                    "formats": ["markdown"]  # Request markdown format
                }
                
                # Make the API request
                response = requests.post(api_url, headers=headers, json=payload, timeout=30)
                response.raise_for_status()
                
                # Parse the response
                result = response.json()
                
                if result.get('success') and 'data' in result:
                    if 'markdown' in result['data']:
                        scraped_data.append(result['data']['markdown'])
                        print(f"✅ Successfully scraped: {url}")
                    else:
                        error_msg = f"Firecrawl returned no markdown content for {url}"
                        scraped_data.append(error_msg)
                        print(error_msg)
                else:
                    error_msg = f"Firecrawl API error for {url}: {result.get('error', 'Unknown error')}"
                    scraped_data.append(error_msg)
                    print(error_msg)
                    
            except requests.exceptions.RequestException as e:
                error_msg = f"Firecrawl request failed for {url}: {str(e)}"
                scraped_data.append(error_msg)
                print(error_msg)
            except Exception as e:
                error_msg = f"Unexpected error scraping {url}: {str(e)}"
                scraped_data.append(error_msg)
                print(error_msg)
                
        return scraped_data

    def process_with_openai(self, content, question):
        """Use OpenRouter to process content and answer question"""
        client = self.get_client()
        
        prompt = f"""
        Based on the following news articles content, please answer this question: {question}
        
        News Articles Content:
        {content}
        
        Please provide a comprehensive answer that:
        1. Directly addresses the question
        2. Cites information from the articles
        3. Is concise but informative (200-300 words)
        4. Maintains a neutral, factual tone
        """

        try:
            completion = client.chat.completions.create(
                extra_headers={
                    "HTTP-Referer": "http://localhost:8000",  # Your site URL
                    "X-Title": "News Analysis App",  # Your app name
                },
                model="openai/gpt-oss-20b:free",
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                max_tokens=500
            )
            return completion.choices[0].message.content
        except Exception as e:
            return f"Error processing with OpenRouter: {str(e)}"

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            instance = serializer.save()

            urls = serializer.validated_data["news_article_urls"]
            question = serializer.validated_data["user_prompt"]

            print(f"Processing {len(urls)} URLs with question: {question}")

            # Step 1: Scrape articles with Firecrawl
            print("Step 1: Scraping with Firecrawl...")
            scraped_content = self.scrape_with_firecrawl(urls)
            
            # Check if we got any meaningful content
            valid_content = [content for content in scraped_content 
                           if not any(error in content for error in [
                               "Firecrawl failed", 
                               "Firecrawl returned",
                               "Firecrawl API error",
                               "Firecrawl request failed",
                               "Unexpected error"
                           ]) and len(content.strip()) > 100]
            
            if not valid_content:
                return Response({
                    "answer": "Unable to extract meaningful content from the provided URLs. Please check if the URLs are accessible and your Firecrawl API key is valid."
                }, status=status.HTTP_400_BAD_REQUEST)

            # Combine all content for processing
            combined_content = "\n\n".join(valid_content)
            print(f"Successfully scraped {len(valid_content)} articles")

            # Step 2: Process with OpenRouter
            print("Step 2: Processing with OpenRouter...")
            answer = self.process_with_openai(combined_content, question)
            print("Answer generated successfully")

            # Return final answer
            return Response({"answer": answer}, status=status.HTTP_201_CREATED)
            
        except Exception as e:
            print(f"Error in create method: {e}")
            return Response({
                "answer": f"An error occurred while processing your request: {str(e)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)