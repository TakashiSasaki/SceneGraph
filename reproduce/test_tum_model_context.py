"""Validate the bounded GGUF header reader without shipping model data."""
import io
import struct
import unittest
from tum_model_context import context


def string(value):
    return struct.pack("<Q",len(value))+value.encode()


def file(tag=4):
    return (struct.pack("<4sIQQ",b"GGUF",3,1,3)
            +string("general.architecture")+struct.pack("<I",8)+string("demo")
            +string("general.tags")+struct.pack("<IIQ",9,8,1)+string("label")
            +string("demo.context_length")+struct.pack("<I",tag)
            +struct.pack("<Q" if tag==10 else "<I",262144))


class Context(unittest.TestCase):
    def test_type_and_position(self):
        for tag,size in ((4,4),(10,8)):
            raw = file(tag)
            fields = context(io.BytesIO(raw))
            self.assertEqual(fields, dict(key="demo.context_length",value_offset=len(raw)-size,
                                          type_id=tag,context_length=262144))

    def test_not_an_unchecked_byte_search(self):
        for data in (file()[:-1], b"ABCD"+file()[4:],file().replace(b"demo.",b"diff."),file(5),
                     file()[:24]+struct.pack("<Q",2**63)):
            with self.assertRaises(ValueError):
                context(io.BytesIO(data))


if __name__ == "__main__":
    unittest.main()
