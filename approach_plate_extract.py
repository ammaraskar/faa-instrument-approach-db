from plate_analyzer import extract_information_from_plate
from plate_analyzer import scrape_faa_dtpp_zip, cifp_analysis
import sys

# Exit with an error if more than this fraction of plates fail, so that CI
# doesn't publish a mostly empty release. Normally under 1% of them fail.
MAX_FAILURE_RATE = 0.05

if __name__ == "__main__":
    # extract_information_from_plate("../../Downloads/06065R8.PDF", debug=True)
    # extract_information_from_plate("test_data/05222VT15.pdf", debug=True)
    # extract_information_from_plate("test_data/05889LDE.pdf", debug=True)

    # cifp_analysis.analyze_cifp_file("../../Downloads/faa_dttp/FAACIFP18")

    if len(sys.argv) > 1:
        folder = sys.argv[1]
        cifp_file = sys.argv[2]
    else:
        folder = "../../Downloads/faa_dttp/250320"
        cifp_file = "../../Downloads/faa_dttp/250320/FAACIFP18"

    results = scrape_faa_dtpp_zip.analyze_dtpp_zips(
        folder,
        cifp_file=cifp_file,
    )
    with open("approaches.json", "w") as f:
        f.write(results.model_dump_json())

    failure_rate = scrape_faa_dtpp_zip.get_failure_rate(results)
    print(f"{len(results.failures)} plates failed ({failure_rate:.1%})")
    if failure_rate > MAX_FAILURE_RATE:
        sys.exit(
            f"Failure rate {failure_rate:.1%} is over the "
            f"{MAX_FAILURE_RATE:.0%} limit, see the failures above."
        )
