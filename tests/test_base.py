import pytest

from app.sources.base import JobSource


class _Concrete(JobSource):
    source_id = "test"

    async def search(self, query_config):
        return []

    async def extract(self, context):
        return []

    def normalize(self, raw_job):
        raise NotImplementedError

    async def health_check(self):
        return True


def test_contract_is_abstract():
    with pytest.raises(TypeError):
        JobSource()  # type: ignore[abstract]


def test_concrete_adapter_instantiates():
    assert isinstance(_Concrete(), JobSource)
    assert _Concrete().source_id == "test"


def test_missing_method_still_abstract():
    class Partial(JobSource):
        pass

    with pytest.raises(TypeError):
        Partial()  # type: ignore[abstract]