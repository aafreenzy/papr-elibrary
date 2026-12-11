from django.core.management.base import BaseCommand

from recommendations.evaluation import RecommenderEvaluator


class Command(BaseCommand):
    help = 'Runs reproducible offline train/test evaluation on the hybrid recommendation engine.'

    def add_arguments(self, parser):
        parser.add_argument('--k', type=int, default=5, help='Top-K cutoff for Precision@K, Recall@K, NDCG@K.')

    def handle(self, *args, **options):
        k = options['k']
        report = RecommenderEvaluator(k=k).evaluate()
        self.stdout.write(self.style.SUCCESS(f'=== Offline Recommendation Evaluation (K={report.k}) ==='))
        self.stdout.write(f'Evaluated Users : {report.evaluated_users}')
        self.stdout.write(f'Precision@{report.k}     : {report.precision_at_k:.4f}')
        self.stdout.write(f'Recall@{report.k}        : {report.recall_at_k:.4f}')
        self.stdout.write(f'F1@{report.k}            : {report.f1_at_k:.4f}')
        self.stdout.write(f'NDCG@{report.k}          : {report.ndcg_at_k:.4f}')
        self.stdout.write(f'Coverage        : {report.coverage:.4f}')
        self.stdout.write(f'Diversity       : {report.diversity:.4f}')
        self.stdout.write(f'Note            : {report.note}')
