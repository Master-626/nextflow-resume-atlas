nextflow.enable.dsl=2
params.order = 'amber,teal'

process SORT_WORDS {
    tag { label }
    cache 'deep'
    input:
    tuple val(label), path(words)
    output:
    tuple val(label), path('sorted.txt')
    script:
    """
    LC_ALL=C sort "$words" > sorted.txt
    """
}

process COUNT_LINES {
    tag { label }
    input:
    tuple val(label), path(sorted)
    output:
    tuple val(label), path('count.txt')
    script:
    """
    wc -l < "$sorted" > count.txt
    """
}

workflow {
    seeds = Channel.fromList(params.order.tokenize(',')).map { key ->
        tuple(key, file("inputs/${key}.txt", checkIfExists: true))
    }
    COUNT_LINES(SORT_WORDS(seeds))
}
