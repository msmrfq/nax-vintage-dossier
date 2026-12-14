#!/usr/bin/env python3
"""
Vintage Dossier PRO - Capability Adapters
Abstracts external AI capabilities (TTS, SFX generation, Research) behind interfaces.
All capabilities are optional with graceful fallbacks.
"""

import os
import json
import subprocess
import shutil
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, BinaryIO
from pathlib import Path
from dataclasses import dataclass
import platform


@dataclass
class CapabilityStatus:
    name: str
    available: bool
    provider: str = ""
    details: str = ""
    error: str = ""


class TTSProvider(ABC):
    """Abstract base class for Text-to-Speech providers"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        pass
    
    @abstractmethod
    def list_voices(self) -> List[Dict[str, str]]:
        """Return list of available voices: [{id, name, description, language}]"""
        pass
    
    @abstractmethod
    def generate(self, text: str, voice_id: str, output_path: str) -> bool:
        """Generate speech to output_path. Return True on success."""
        pass


class ElevenLabsTTS(TTSProvider):
    """ElevenLabs TTS provider"""
    
    @property
    def name(self) -> str:
        return "elevenlabs"
    
    def is_available(self) -> bool:
        # Check for API key in environment
        return bool(os.environ.get("ELEVENLABS_API_KEY"))
    
    def list_voices(self) -> List[Dict[str, str]]:
        if not self.is_available():
            return []
        # Would call ElevenLabs API here
        # For now return known good voices for documentary narration
        return [
            {"id": "pNInz6obpgDQGcFmaJgB", "name": "Adam", "description": "Deep, authoritative male", "language": "en"},
            {"id": "VR6AewLTigWG4xSOukaG", "name": "Arnold", "description": "Gravitas, documentary style", "language": "en"},
            {"id": "TxGEqnHWrfWFTfGW9XjX", "name": "Josh", "description": "Calm, measured narrator", "language": "en"},
        ]
    
    def generate(self, text: str, voice_id: str, output_path: str) -> bool:
        if not self.is_available():
            return False
        # Would use requests to call ElevenLabs API
        # import requests
        # url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        # headers = {"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"}
        # data = {"text": text, "model_id": "eleven_monolingual_v1", "voice_settings": {"stability": 0.5, "similarity_boost": 0.75}}
        # response = requests.post(url, headers=headers, json=data)
        # if response.status_code == 200:
        #     with open(output_path, 'wb') as f:
        #         f.write(response.content)
        #     return True
        return False


class OpenAITTS(TTSProvider):
    """OpenAI TTS provider"""
    
    @property
    def name(self) -> str:
        return "openai"
    
    def is_available(self) -> bool:
        return bool(os.environ.get("OPENAI_API_KEY"))
    
    def list_voices(self) -> List[Dict[str, str]]:
        if not self.is_available():
            return []
        return [
            {"id": "onyx", "name": "Onyx", "description": "Deep male voice", "language": "en"},
            {"id": "echo", "name": "Echo", "description": "Balanced male voice", "language": "en"},
            {"id": "fable", "name": "Fable", "description": "British male narrator", "language": "en"},
        ]
    
    def generate(self, text: str, voice_id: str, output_path: str) -> bool:
        if not self.is_available():
            return False
        # Would use openai library
        # client = openai.OpenAI()
        # response = client.audio.speech.create(model="tts-1-hd", voice=voice_id, input=text)
        # response.stream_to_file(output_path)
        return False


class SystemTTS(TTSProvider):
    """System TTS (Windows SAPI, macOS say, Linux espeak)"""
    
    @property
    def name(self) -> str:
        return "system"
    
    def is_available(self) -> bool:
        system = platform.system()
        if system == "Windows":
            return True  # PowerShell has Add-Type System.Speech
        elif system == "Darwin":
            return shutil.which("say") is not None
        elif system == "Linux":
            return shutil.which("espeak") is not None or shutil.which("spd-say") is not None
        return False
    
    def list_voices(self) -> List[Dict[str, str]]:
        system = platform.system()
        if system == "Windows":
            return [
                {"id": "Microsoft David Desktop", "name": "David", "description": "US English male", "language": "en-US"},
                {"id": "Microsoft Zira Desktop", "name": "Zira", "description": "US English female", "language": "en-US"},
                {"id": "Microsoft Mark Desktop", "name": "Mark", "description": "US English male", "language": "en-US"},
            ]
        elif system == "Darwin":
            # Parse `say -v ?` output
            return [
                {"id": "Alex", "name": "Alex", "description": "US English male (high quality)", "language": "en-US"},
                {"id": "Daniel", "name": "Daniel", "description": "British English male", "language": "en-GB"},
                {"id": "Tom", "name": "Tom", "description": "US English male", "language": "en-US"},
            ]
        elif system == "Linux":
            return [
                {"id": "en", "name": "Default", "description": "System default voice", "language": "en"},
            ]
        return []
    
    def generate(self, text: str, voice_id: str, output_path: str) -> bool:
        system = platform.system()
        try:
            if system == "Windows":
                # Use PowerShell with System.Speech
                ps_script = f'''
                Add-Type -AssemblyName System.Speech
                $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
                $synth.SelectVoice("{voice_id}")
                $synth.SetOutputToWaveFile("{output_path}")
                $synth.Speak("{text.replace('"', '""')}")
                $synth.Dispose()
                '''
                result = subprocess.run(["powershell", "-Command", ps_script], capture_output=True, timeout=60)
                return result.returncode == 0
            
            elif system == "Darwin":
                result = subprocess.run(["say", "-v", voice_id, "-o", output_path, text], capture_output=True, timeout=60)
                return result.returncode == 0
            
            elif system == "Linux":
                if shutil.which("espeak"):
                    result = subprocess.run(["espeak", "-v", voice_id, "-w", output_path, text], capture_output=True, timeout=60)
                    return result.returncode == 0
                elif shutil.which("spd-say"):
                    result = subprocess.run(["spd-say", "-o", output_path, text], capture_output=True, timeout=60)
                    return result.returncode == 0
            
        except Exception as e:
            print(f"System TTS error: {e}")
        return False


class SFXProvider(ABC):
    """Abstract base class for Sound Effect generation providers"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        pass
    
    @abstractmethod
    def generate(self, prompt: str, duration: float, output_path: str) -> bool:
        """Generate SFX to output_path. Return True on success."""
        pass


class ElevenLabsSFX(SFXProvider):
    """ElevenLabs Sound Effects provider"""
    
    @property
    def name(self) -> str:
        return "elevenlabs_sfx"
    
    def is_available(self) -> bool:
        return bool(os.environ.get("ELEVENLABS_API_KEY"))
    
    def generate(self, prompt: str, duration: float, output_path: str) -> bool:
        if not self.is_available():
            return False
        # Would call ElevenLabs SFX API
        # POST https://api.elevenlabs.io/v1/sound-generation
        return False


class ResearchProvider(ABC):
    """Abstract base class for Research/Web Search providers"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        pass
    
    @abstractmethod
    def search(self, query: str, max_results: int = 10) -> List[Dict[str, str]]:
        """Search web, return [{title, url, snippet}]"""
        pass
    
    @abstractmethod
    def fetch(self, url: str) -> str:
        """Fetch and extract text content from URL"""
        pass


class FirecrawlResearch(ResearchProvider):
    """Firecrawl research provider (via MCP)"""
    
    @property
    def name(self) -> str:
        return "firecrawl"
    
    def is_available(self) -> bool:
        # Check if Firecrawl MCP is configured
        return False  # Would check MCP connection
    
    def search(self, query: str, max_results: int = 10) -> List[Dict[str, str]]:
        return []
    
    def fetch(self, url: str) -> str:
        return ""


class BrowserResearch(ResearchProvider):
    """Browser-based research (via OpenCode browse tool)"""
    
    @property
    def name(self) -> str:
        return "browser"
    
    def is_available(self) -> bool:
        # Available if OpenCode browse tool works
        return True
    
    def search(self, query: str, max_results: int = 10) -> List[Dict[str, str]]:
        # Would use OpenCode's browse tool
        # This is a placeholder - actual implementation would use the browse MCP
        return []
    
    def fetch(self, url: str) -> str:
        # Would use browse tool to fetch page content
        return ""


class CapabilityRegistry:
    """Registry for all capability providers with auto-detection"""
    
    def __init__(self):
        self.tts_providers: List[TTSProvider] = [
            ElevenLabsTTS(),
            OpenAITTS(),
            SystemTTS(),
        ]
        self.sfx_providers: List[SFXProvider] = [
            ElevenLabsSFX(),
        ]
        self.research_providers: List[ResearchProvider] = [
            BrowserResearch(),
            FirecrawlResearch(),
        ]
    
    def get_available_tts(self) -> List[TTSProvider]:
        return [p for p in self.tts_providers if p.is_available()]
    
    def get_available_sfx(self) -> List[SFXProvider]:
        return [p for p in self.sfx_providers if p.is_available()]
    
    def get_available_research(self) -> List[ResearchProvider]:
        return [p for p in self.research_providers if p.is_available()]
    
    def get_tts_by_name(self, name: str) -> Optional[TTSProvider]:
        for p in self.tts_providers:
            if p.name == name and p.is_available():
                return p
        return None
    
    def detect_all(self) -> Dict[str, List[CapabilityStatus]]:
        """Detect all capabilities and return status"""
        return {
            "tts": [
                CapabilityStatus(p.name, p.is_available(), p.name, f"{len(p.list_voices())} voices")
                for p in self.tts_providers
            ],
            "sfx": [
                CapabilityStatus(p.name, p.is_available(), p.name)
                for p in self.sfx_providers
            ],
            "research": [
                CapabilityStatus(p.name, p.is_available(), p.name)
                for p in self.research_providers
            ],
        }
    
    def print_status(self):
        """Print capability detection results"""
        status = self.detect_all()
        print("=== Capability Detection ===")
        for category, caps in status.items():
            print(f"\n{category.upper()}:")
            for cap in caps:
                status_str = "✅" if cap.available else "❌"
                print(f"  {status_str} {cap.name}: {cap.details}")


# Global registry instance
registry = CapabilityRegistry()


def get_tts_provider(preferred: str = None) -> Optional[TTSProvider]:
    """Get best available TTS provider"""
    if preferred:
        provider = registry.get_tts_by_name(preferred)
        if provider:
            return provider
    
    available = registry.get_available_tts()
    if available:
        return available[0]  # Return first available
    return None


def generate_voiceover(text: str, voice_id: str, output_path: str, preferred_provider: str = None) -> bool:
    """Generate voiceover using best available provider"""
    provider = get_tts_provider(preferred_provider)
    if not provider:
        return False
    
    print(f"Generating voiceover with {provider.name} ({voice_id})...")
    return provider.generate(text, voice_id, output_path)


def list_available_voices(provider_name: str = None) -> List[Dict[str, str]]:
    """List all available voices across providers"""
    voices = []
    for provider in registry.get_available_tts():
        if provider_name and provider.name != provider_name:
            continue
        for voice in provider.list_voices():
            voice["provider"] = provider.name
            voices.append(voice)
    return voices


if __name__ == "__main__":
    registry.print_status()
    print("\nAvailable voices:")
    for voice in list_available_voices():
        print(f"  [{voice['provider']}] {voice['id']}: {voice['name']} - {voice['description']}")