"""Session-local accounts. Forking starts a clean experiment and preserves the parent."""
from .broker import Paper

class Accounts:
    def __init__(self):
        self._accounts={}
        self._archived=set()

    def create(self,name,initial,costs,lots):
        if not name or name in self._accounts:
            raise ValueError('account name missing or already used')
        account=Paper(initial,costs,lots)
        self._accounts[name]=account
        return account

    def fork(self,source,name):
        old=self._accounts[source]
        return self.create(name,old.initial,old.costs,old.lots)

    def archive(self,name,now):
        b=self._accounts[name]
        if b.positions():
            raise ValueError('cannot archive unsettled holdings')
        b.pause(now)
        self._archived.add(name)

    def resume(self,name):
        if name in self._archived:
            raise ValueError('archived account')
        self._accounts[name].paused=False
