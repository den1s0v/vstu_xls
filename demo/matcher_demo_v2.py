import sys
from importlib.resources import files
from pathlib import Path
from pprint import pprint

from loguru import logger

from vstuxls.converters.xlsx import ExcelGrid
# from vstuxls.grammar2d import GrammarMatcher, read_grammar
from vstuxls.grammar2d.compiler import compile_grammar
from vstuxls.grammar2d.compiler.engine import Engine

if __name__ == '__main__':
    # redefine logging level defaulting to DEBUG
    logger.remove()
    logger.add(sys.stderr, level='INFO')

    DATA = Path(__file__).parent.parent / 'tests' / 'test_data'
    # CNF_V1 = DATA / 'cnf' / 'grammar_root.yml'
    CNF_V2 = DATA / 'cnf_v2' / 'grammar_root.yml'
    CNF_V2_DIR = DATA / 'cnf_v2'
    MINI = DATA / 'ФЭВТ 3 курс 2026 mini.xlsx'
    FEU3 = DATA / 'ОН_ФЭУ_3 курс.xlsx'

    result = compile_grammar(CNF_V2)

    # grid_vstu_fevt4 = ExcelGrid.read_xlsx(Path('../tests/test_data/ОН_ФЭВТ_4 курс 2023.xlsx'))
    grid_vstu_feu3 = ExcelGrid.read_xlsx(FEU3)

    # gm = GrammarMatcher(grammar=vstu_grammar)

    r2 = Engine(result.ir).run(grid_vstu_feu3)

    print('Roots found:', len(r2.roots))

    match_root = r2.roots

    # matched_documents = gm.run_match(grid_vstu_feu3)
    #
    # # view lesson instances
    # ## for p in gm.grammar.patterns.values():
    # p = gm.grammar['lesson']
    # if p:
    #     matches = gm.get_pattern_matches(p)
    #     print('::', p.name, ':', len(matches), 'matches ::')
    #     pprint([m.get_content()
    #             for m in matches])
    #     print()

    print('End of the demo.')
