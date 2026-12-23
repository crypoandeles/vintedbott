"""
ResellingAgent - Session Manager
Handles rotation between multiple accounts for Vinted and Wallapop.
"""

import random
import time
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from loguru import logger


@dataclass
class AccountSession:
    """Represents a session for a single account."""
    email: str
    password: str
    platform: str  # 'vinted' or 'wallapop'
    cookies: Dict = field(default_factory=dict)
    is_logged_in: bool = False
    last_used: Optional[datetime] = None
    consecutive_failures: int = 0
    is_blocked: bool = False
    blocked_until: Optional[datetime] = None
    total_requests: int = 0
    successful_requests: int = 0
    
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 1.0
        return self.successful_requests / self.total_requests
    
    def mark_used(self):
        """Mark this session as recently used."""
        self.last_used = datetime.now()
        self.total_requests += 1
    
    def mark_success(self):
        """Mark a successful request."""
        self.successful_requests += 1
        self.consecutive_failures = 0
    
    def mark_failure(self):
        """Mark a failed request."""
        self.consecutive_failures += 1
        if self.consecutive_failures >= 5:
            self.block_session(minutes=30)
    
    def block_session(self, minutes: int = 30):
        """Block this session for a period."""
        self.is_blocked = True
        self.blocked_until = datetime.now() + timedelta(minutes=minutes)
        logger.warning(f"Account {self.email} blocked for {minutes} minutes")
    
    def is_available(self) -> bool:
        """Check if this session is available for use."""
        if self.is_blocked:
            if self.blocked_until and datetime.now() > self.blocked_until:
                self.is_blocked = False
                self.blocked_until = None
                self.consecutive_failures = 0
                return True
            return False
        return True


class SessionManager:
    """
    Manages multiple account sessions with rotation logic.
    Implements round-robin with failure-aware selection.
    """
    
    def __init__(self, platform: str, accounts: List[Dict[str, str]]):
        self.platform = platform
        self.sessions: List[AccountSession] = []
        self.current_index = 0
        
        # Initialize sessions from account configs
        for account in accounts:
            session = AccountSession(
                email=account.get("email", ""),
                password=account.get("password", ""),
                platform=platform
            )
            self.sessions.append(session)
        
        if not self.sessions:
            logger.warning(f"No accounts configured for {platform}. Using anonymous mode.")
            # Create a single anonymous session
            self.sessions.append(AccountSession(
                email="anonymous",
                password="",
                platform=platform
            ))
        
        logger.info(f"SessionManager initialized for {platform} with {len(self.sessions)} accounts")
    
    def get_next_session(self) -> Optional[AccountSession]:
        """
        Get the next available session using round-robin rotation.
        Skips blocked sessions.
        """
        if not self.sessions:
            return None
        
        # Try to find an available session
        attempts = 0
        while attempts < len(self.sessions):
            session = self.sessions[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.sessions)
            
            if session.is_available():
                return session
            
            attempts += 1
        
        # All sessions blocked - return the one with shortest block time
        logger.error(f"All {self.platform} sessions are blocked!")
        available_sessions = [s for s in self.sessions if s.blocked_until]
        if available_sessions:
            shortest = min(available_sessions, key=lambda s: s.blocked_until)
            return shortest
        
        return self.sessions[0]  # Fallback
    
    def get_best_session(self) -> Optional[AccountSession]:
        """
        Get the best available session based on success rate and availability.
        """
        available = [s for s in self.sessions if s.is_available()]
        if not available:
            return self.get_next_session()
        
        # Sort by success rate (descending), then by least recently used
        best = max(available, key=lambda s: (s.success_rate, -(s.last_used.timestamp() if s.last_used else 0)))
        return best
    
    def mark_session_used(self, session: AccountSession):
        """Mark a session as used."""
        session.mark_used()
    
    def mark_session_success(self, session: AccountSession):
        """Mark a session request as successful."""
        session.mark_success()
    
    def mark_session_failure(self, session: AccountSession):
        """Mark a session request as failed."""
        session.mark_failure()
    
    def update_cookies(self, session: AccountSession, cookies: Dict):
        """Update cookies for a session."""
        session.cookies.update(cookies)
        session.is_logged_in = True
    
    def get_session_status(self) -> List[Dict]:
        """Get status of all sessions for monitoring."""
        return [
            {
                "email": s.email,
                "platform": s.platform,
                "is_logged_in": s.is_logged_in,
                "is_blocked": s.is_blocked,
                "blocked_until": s.blocked_until.isoformat() if s.blocked_until else None,
                "consecutive_failures": s.consecutive_failures,
                "success_rate": f"{s.success_rate:.2%}",
                "total_requests": s.total_requests,
                "last_used": s.last_used.isoformat() if s.last_used else None,
            }
            for s in self.sessions
        ]
    
    def reset_all_sessions(self):
        """Reset all sessions (clear blocks, failures)."""
        for session in self.sessions:
            session.is_blocked = False
            session.blocked_until = None
            session.consecutive_failures = 0
        logger.info(f"All {self.platform} sessions reset")
