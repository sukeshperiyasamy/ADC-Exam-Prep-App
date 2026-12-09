/**
 * Load ONLY the 17 ADC mock exam sets into whichever database DATABASE_URL points at.
 * Unlike `prisma/seed.ts` it does not touch users, passwords, the original Part 1
 * exam or bundle copy, so it is the safe way to add the sets to production.
 *
 *   npx tsx scripts/seed-adc-mock-sets.ts          # dry run: shows host + what exists
 *   npx tsx scripts/seed-adc-mock-sets.ts --yes    # actually write
 *   npx tsx scripts/seed-adc-mock-sets.ts --yes --force   # also rewrite questions of unchanged sets
 *
 * Requires the `adc` vendor and the `adc-written-exam-prep-bundle` bundle to exist.
 * Load the target connection strings into the shell first (see HANDOFF.md §A);
 * the dotenv files are NOT read for the production target on purpose.
 */
import { PrismaClient } from '@prisma/client';
import { seedAdcMockSets } from '../prisma/seeds/adc-mock-sets';

const db = new PrismaClient();
const yes = process.argv.includes('--yes');
const force = process.argv.includes('--force');

async function main() {
  const url = process.env.DATABASE_URL ?? '';
  const host = url.replace(/^.*@/, '').replace(/[/?].*$/, '') || '(DATABASE_URL not set)';
  console.log(`Target database host: ${host}`);

  const vendor = await db.vendor.findUnique({ where: { slug: 'adc' } });
  const bundle = await db.bundle.findUnique({ where: { slug: 'adc-written-exam-prep-bundle' } });
  const mockExams = await db.exam.count({ where: { slug: { startsWith: 'adc-mock-exam-set-' } } });
  const mockQs = await db.question.count({ where: { generatedBy: 'manual:adc-mock-sets-seed' } });
  console.log({ vendorExists: !!vendor, bundleExists: !!bundle, mockExamsPresent: mockExams, mockQuestionsPresent: mockQs });

  if (!vendor || !bundle) {
    console.error('Vendor "adc" or bundle "adc-written-exam-prep-bundle" is missing here; refusing to continue.');
    process.exitCode = 1;
    return;
  }
  if (!yes) {
    console.log('Dry run only. Re-run with --yes to write 17 exams / 960 questions to this database.');
    return;
  }
  const result = await seedAdcMockSets(db, { force });
  for (const e of result.exams) console.log(`✓ ${e.slug}: ${e.questionCount} questions${e.replaced ? ' (loaded)' : ' (unchanged)'}`);
}

main().catch((e) => { console.error(e); process.exit(1); }).finally(() => db.$disconnect());
