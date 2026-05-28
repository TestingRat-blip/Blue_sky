import random

GENE_MIN = 0.1
GENE_MAX = 2.0

def inherit_genome(genome_a, genome_b):
    offspring = {}
    for gene in genome_a:
        val_a = genome_a[gene]
        val_b = genome_b.get(gene, 1.0)

        low  = min(val_a, val_b)
        high = max(val_a, val_b)
        value = random.uniform(low, high)

        if random.random() < 0.05:
            value += random.uniform(-0.15, 0.15)

        if random.random() < 0.01:
            value += random.uniform(-0.5, 0.5)

        offspring[gene] = max(GENE_MIN, min(GENE_MAX, value))

    return offspring

def average_gene_score(genome):
    return sum(genome.values()) / len(genome)

def apex_threshold_reached(genome, threshold=1.5):
    return average_gene_score(genome) >= threshold

def check_lineage_apex(creatures, threshold=1.5):
    """
    Groups creatures by lineage, checks average gene score per lineage.
    Returns set of lineage_ids that have crossed the apex threshold.
    """
    lineage_genes = {}
    for c in creatures:
        if not c.alive:
            continue
        lid = c.lineage_id
        if lid not in lineage_genes:
            lineage_genes[lid] = []
        lineage_genes[lid].append(average_gene_score(c.genome))

    apex_lineages = set()
    for lid, scores in lineage_genes.items():
        avg = sum(scores) / len(scores)
        if avg >= threshold:
            apex_lineages.add(lid)

    return apex_lineages