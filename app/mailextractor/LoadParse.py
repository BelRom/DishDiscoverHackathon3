import glob
import mailparser

def load_eml_files(path_pattern: str):
    for filepath in glob.glob(path_pattern):
        mail = mailparser.parse_from_file(filepath)
        yield filepath, mail