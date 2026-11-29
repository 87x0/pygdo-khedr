from gdo.base.GDT import GDT
from gdo.base.Method import Method
from gdo.core.GDT_RestOfText import GDT_RestOfText
from gdo.core.GDT_UInt import GDT_UInt


class hubreply(Method):
    """$hubreply <job> <text> - Khedr only (bash/TCP): answer the open hub agent job once."""

    @classmethod
    def gdo_trig(cls) -> str:
        return 'hubreply'

    def gdo_user_permission(self) -> str | None:
        return 'owner'

    def gdo_parameters(self) -> list[GDT]:
        return [GDT_UInt('job').not_null().positional(), GDT_RestOfText('text').not_null()]

    async def gdo_execute(self) -> GDT:
        if self._env_user.get_name() != 'khedr' or self._env_user.get_server().get_name() not in ('TCP', 'Bash'):
            return self.empty('Only Khedr can answer hub jobs.')
        from gdo.khedr import hub_agent
        ok = hub_agent.reply(int(self.param_val('job')), self.param_val('text'))
        return self.empty('Answer handed to the hub.' if ok else 'No open job with that id (late or already answered).')
