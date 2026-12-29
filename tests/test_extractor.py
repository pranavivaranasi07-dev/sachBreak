import unittest
from sachbreak.extractor import extract_packages


def names(text):
    return {p["name"] for p in extract_packages(text)}


class ExtractorTests(unittest.TestCase):
    def test_python(self):
        text = "```python\nimport os, cv2\nfrom sklearn.svm import SVC\nfrom .local import x\n```"
        self.assertEqual(names(text), {"opencv-python", "scikit-learn"})

    def test_javascript(self):
        text = "```js\nconst fs = require('fs');\nimport x from '@scope/pkg/sub';\nimport y from './y';\n```"
        self.assertEqual(names(text), {"@scope/pkg"})

    def test_install_commands(self):
        text = "```bash\npip install -U requests==2.0 flask[async]\nnpm i express@4 -D\npip install -r requirements.txt\n```"
        self.assertEqual(names(text), {"requests", "flask", "express"})

    def test_hinglish_and_hindi_prose_is_not_a_package(self):
        text = "Pehle pip install karo phir code chalao. सबसे पहले `pip install pandas` चलाएँ।"
        self.assertEqual(names(text), {"pandas"})


if __name__ == "__main__":
    unittest.main()
