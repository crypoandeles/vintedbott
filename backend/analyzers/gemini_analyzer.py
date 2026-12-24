"""
ResellingAgent - Analyzers Package
AI-powered product analysis using Gemini.
"""

import base64
import asyncio
import httpx
from typing import Optional, Dict, List, Any
from loguru import logger
from config.settings import settings


class GeminiAnalyzer:
    """
    Analyzes product listings using Google Gemini Pro.
    Identifies exact products from title, description, and images.
    """
    
    def __init__(self):
        self.api_key = settings.gemini_api_key
        self.model = settings.gemini_model
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
    
    async def _call_gemini(self, prompt: str, images: List[str] = None) -> Dict:
        """
        Call Gemini API with text and optional images.
        Returns the parsed response.
        """
        url = f"{self.base_url}/models/{self.model}:generateContent?key={self.api_key}"
        
        # Build content parts
        parts = []
        
        # Add images (first 2)
        if images:
            for img_url in images[:2]:
                try:
                    async with httpx.AsyncClient(timeout=30) as client:
                        response = await client.get(img_url)
                        if response.status_code == 200:
                            img_data = base64.standard_b64encode(response.content).decode('utf-8')
                            parts.append({
                                "inline_data": {
                                    "mime_type": "image/jpeg",
                                    "data": img_data
                                }
                            })
                except Exception as e:
                    logger.warning(f"Failed to download image {img_url}: {e}")
        
        # Add text prompt
        parts.append({"text": prompt})
        
        payload = {
            "contents": [{"parts": parts}],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 2048,
                "responseMimeType": "application/json",
            }
        }
        
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                
                # Extract text from response
                text = result["candidates"][0]["content"]["parts"][0]["text"]
                
                # Parse JSON from response
                import json
                try:
                    return json.loads(text)
                except json.JSONDecodeError:
                    # Try to extract JSON from text
                    import re
                    json_match = re.search(r'\{[^}]*\}', text, re.DOTALL)
                    if json_match:
                        return json.loads(json_match.group())
                    return {"error": "Could not parse response", "raw": text}
                    
        except httpx.HTTPStatusError as e:
            logger.error(f"Gemini API error: {e.response.status_code} - {e.response.text}")
            return {"error": f"API error: {e.response.status_code}"}
        except Exception as e:
            logger.error(f"Gemini analysis error: {e}")
            return {"error": str(e)}
    
    async def identify_product(self, title: str, description: str, 
                               image_urls: List[str] = None) -> Dict:
        """
        Identify the exact product from a listing.
        Returns structured product information.
        """
        prompt = f"""Analiza este listing de segunda mano e identifica el producto exacto.

Título: {title}
Descripción: {description or 'Sin descripción'}

Responde en formato JSON con la siguiente estructura:
{{
    "product_name": "Nombre exacto del producto (marca + modelo)",
    "brand": "Marca",
    "model": "Modelo específico",
    "category": "electronics/videogames/sneakers/fashion/lego/other",
    "condition": "Estado del producto (nuevo/seminuevo/buen estado/aceptable)",
    "estimated_new_price": precio_en_euros_del_producto_nuevo,
    "estimated_used_price": precio_medio_en_euros_de_segunda_mano,
    "confidence": 0.0_a_1.0,
    "notes": "Notas adicionales sobre el producto"
}}

Sé preciso con el modelo y marca. Si no estás seguro, indica un confidence bajo."""

        result = await self._call_gemini(prompt, image_urls)
        return result
    
    async def estimate_market_price(self, product_name: str, condition: str,
                                    image_urls: List[str] = None) -> Dict:
        """
        Estimate the market price for a specific product in second-hand market.
        """
        prompt = f"""Estima el precio de mercado en segunda mano para este producto en plataformas como Vinted y Wallapop en España.

Producto: {product_name}
Estado: {condition}

Responde en formato JSON:
{{
    "market_price_avg": precio_medio_segunda_mano_euros,
    "market_price_min": precio_minimo_segunda_mano_euros,
    "market_price_max": precio_maximo_segunda_mano_euros,
    "price_new": precio_nuevo_euros,
    "demand_level": "high/medium/low",
    "estimated_days_to_sell": dias_estimados_para_venderse,
    "confidence": 0.0_a_1.0
}}

Basándote en el mercado actual de segunda mano en España."""

        result = await self._call_gemini(prompt, image_urls)
        return result
    
    async def analyze_listing(self, title: str, description: str,
                             image_urls: List[str] = None) -> Dict:
        """
        Full analysis of a listing: identify product + estimate prices.
        Combines both analyses in a single call for efficiency.
        """
        prompt = f"""Analiza este listing de segunda mano de forma completa.

Título: {title}
Descripción: {description or 'Sin descripción'}

Realiza un análisis completo y responde en formato JSON:
{{
    "identification": {{
        "product_name": "Nombre exacto (marca + modelo)",
        "brand": "Marca",
        "model": "Modelo",
        "category": "electronics/videogames/sneakers/fashion/lego/other",
        "condition": "Estado del producto",
        "confidence": 0.0_a_1.0
    }},
    "pricing": {{
        "estimated_new_price": precio_nuevo_euros,
        "market_price_avg": precio_medio_segunda_mano_euros,
        "market_price_min": precio_minimo_euros,
        "market_price_max": precio_maximo_euros,
        "confidence": 0.0_a_1.0
    }},
    "demand": {{
        "demand_level": "high/medium/low",
        "estimated_days_to_sell": dias_estimados,
        "competitiveness": "high/medium/low"
    }},
    "risk_assessment": {{
        "is_suspicious": true/false,
        "risk_reasons": ["lista de razones si es sospechoso"],
        "authenticity_confidence": 0.0_a_1.0
    }},
    "notes": "Notas adicionales"
}}

Sé preciso y realista con los precios del mercado español actual de segunda mano."""

        result = await self._call_gemini(prompt, image_urls)
        return result
    
    async def check_authenticity(self, product_name: str, description: str,
                                 image_urls: List[str] = None, price: float = 0) -> Dict:
        """
        Assess if a listing might be fake or suspicious.
        """
        prompt = f"""Evalúa si este listing podría ser falso o una estafa.

Producto: {product_name}
Descripción: {description or 'Sin descripción'}
Precio: {price}€

Responde en formato JSON:
{{
    "is_likely_fake": true/false,
    "confidence": 0.0_a_1.0,
    "risk_factors": ["lista de factores de riesgo"],
    "positive_signals": ["señales positivas de autenticidad"],
    "recommendation": "safe/caution/avoid"
}}"""

        result = await self._call_gemini(prompt, image_urls)
        return result


# Singleton instance
gemini_analyzer = GeminiAnalyzer()
