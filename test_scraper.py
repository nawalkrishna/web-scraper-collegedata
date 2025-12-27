"""
Test script for the email scraper
Tests email extraction on a sample college website
"""

import logging
from scraper import AICTECollegeScraper

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_email_extraction():
    """Test email extraction on sample colleges"""

    scraper = AICTECollegeScraper()

    # Test colleges with known websites
    test_colleges = [
        {
            'College_Name': 'Indian Institute of Technology Bangalore',
            'City': 'Bangalore',
            'Website': 'https://www.iisc.ac.in'
        },
        {
            'College_Name': 'National Institute of Technology Karnataka',
            'City': 'Surathkal',
            'Website': 'https://www.nitk.ac.in'
        },
        {
            'College_Name': 'BMS College of Engineering',
            'City': 'Bangalore',
            'Website': 'https://www.bmsce.ac.in'
        }
    ]

    logger.info("=" * 70)
    logger.info("TESTING EMAIL EXTRACTION")
    logger.info("=" * 70)

    results = []

    for idx, college in enumerate(test_colleges, 1):
        logger.info(f"\n[Test {idx}/{len(test_colleges)}]")
        logger.info(f"College: {college['College_Name']}")
        logger.info(f"Website: {college['Website']}")

        email = scraper.scrape_college_website(college['Website'])

        if email:
            logger.info(f"✓ Email found: {email}")
            results.append({
                'College_Name': college['College_Name'],
                'City': college['City'],
                'Email': email,
                'Website': college['Website'],
                'Status': 'SUCCESS'
            })
        else:
            logger.warning(f"✗ No email found")
            results.append({
                'College_Name': college['College_Name'],
                'City': college['City'],
                'Email': 'N/A',
                'Website': college['Website'],
                'Status': 'FAILED'
            })

    # Summary
    logger.info("\n" + "=" * 70)
    logger.info("TEST SUMMARY")
    logger.info("=" * 70)

    success_count = sum(1 for r in results if r['Status'] == 'SUCCESS')

    logger.info(f"Total tests: {len(results)}")
    logger.info(f"Successful: {success_count}")
    logger.info(f"Failed: {len(results) - success_count}")
    logger.info(f"Success rate: {success_count/len(results)*100:.1f}%")

    logger.info("\nDetailed results:")
    for result in results:
        status_icon = "✓" if result['Status'] == 'SUCCESS' else "✗"
        logger.info(f"{status_icon} {result['College_Name']}: {result['Email']}")

    return results


def test_email_validation():
    """Test email validation logic"""

    scraper = AICTECollegeScraper()

    logger.info("\n" + "=" * 70)
    logger.info("TESTING EMAIL VALIDATION")
    logger.info("=" * 70)

    test_cases = [
        # Valid official emails
        ("info@college.edu.in", "college.edu.in", True),
        ("admissions@nitk.ac.in", "nitk.ac.in", True),
        ("contact@bmsce.edu.in", "bmsce.edu.in", True),

        # Invalid personal emails
        ("student@gmail.com", "college.edu.in", False),
        ("admin@yahoo.com", "college.edu.in", False),
        ("info@outlook.com", "college.edu.in", False),

        # Domain mismatch but valid institutional
        ("info@othercollege.edu.in", "college.edu.in", True),
    ]

    logger.info("\nTest cases:")

    for email, domain, should_accept in test_cases:
        text = f"Contact us at {email}"
        extracted = scraper.extract_emails_from_text(text, domain)

        is_accepted = email in extracted
        status = "✓" if is_accepted == should_accept else "✗"

        logger.info(f"{status} Email: {email} | Domain: {domain} | Expected: {should_accept} | Got: {is_accepted}")


if __name__ == "__main__":
    logger.info("Starting scraper tests...\n")

    # Test email validation logic
    test_email_validation()

    # Test actual email extraction
    logger.info("\n" + "=" * 70)
    input("Press Enter to test actual website scraping (this will make real HTTP requests)...")
    logger.info("=" * 70)

    test_email_extraction()

    logger.info("\n" + "=" * 70)
    logger.info("ALL TESTS COMPLETED")
    logger.info("=" * 70)
